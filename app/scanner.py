"""Run Semgrep with our local rules on submitted code. Never executes the code."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from app.models import Finding, ScanResult, Severity

RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "semgrep.yml"
SEMGREP_CMD = "semgrep"


def _safe_name(filename: str) -> str:
    """Keep only the basename, with safe characters."""
    name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(filename)).lstrip(".")
    return name or "submitted.py"


def _find_semgrep() -> str | None:
    """Find the Semgrep binary on PATH, else next to the Python interpreter (e.g. a venv's bin/)."""
    found = shutil.which(SEMGREP_CMD)
    if found:
        return found
    beside = Path(sys.executable).parent / SEMGREP_CMD
    return str(beside) if beside.is_file() else None


def _snippet(code: str, line: int) -> str:
    """Return the lines line-1 .. line+1 (1-based) from our own code string."""
    lines = code.splitlines()
    start = max(line - 2, 0)
    return "\n".join(lines[start:line + 1])


def run_scan(code: str, filename: str) -> ScanResult:
    """Scan code with Semgrep. Any failure returns status 'failed' (fail closed)."""
    started = time.monotonic()

    def failed(error: str) -> ScanResult:
        return ScanResult(status="failed", error=error, duration_ms=int((time.monotonic() - started) * 1000))

    semgrep = _find_semgrep()
    if semgrep is None:
        return failed("Semgrep is not available")
    with tempfile.TemporaryDirectory() as tmpdir:
        Path(tmpdir, _safe_name(filename)).write_text(code, encoding="utf-8")
        cmd = [semgrep, "--config", str(RULES_PATH), "--json", "--metrics=off", "--timeout", "30", tmpdir]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return failed("Semgrep timed out")
        except OSError:
            return failed("Semgrep is not available")

    if proc.returncode not in (0, 1):
        return failed(f"Semgrep exited with code {proc.returncode}")
    try:
        output = json.loads(proc.stdout)
        if output["errors"]:
            return failed(f"Semgrep reported {len(output['errors'])} error(s); scan is incomplete")
        results = output["results"]
        findings = []
        for i, r in enumerate(results, start=1):
            meta = r["extra"].get("metadata", {})
            findings.append(Finding(
                id=f"f{i}",
                rule_id=r["check_id"].rsplit(".", 1)[-1],
                title=r["extra"]["message"],
                severity=Severity(meta.get("mal_severity", "MEDIUM")),
                cwe=meta.get("cwe"),
                line=r["start"]["line"],
                snippet=_snippet(code, r["start"]["line"]),
            ))
    except (ValueError, KeyError, TypeError, AttributeError):
        return failed("Semgrep output was not valid JSON")
    return ScanResult(status="ok", findings=findings, duration_ms=int((time.monotonic() - started) * 1000))
