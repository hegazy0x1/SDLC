from pathlib import Path

from app import scanner
from app.models import Severity

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_vulnerable_sample_has_findings():
    result = scanner.run_scan((SAMPLES / "vulnerable.py").read_text(), "vulnerable.py")
    assert result.status == "ok"
    assert len(result.findings) >= 8
    assert any(f.severity == Severity.CRITICAL for f in result.findings)
    assert [f.id for f in result.findings][:2] == ["f1", "f2"]
    assert all("." not in f.rule_id for f in result.findings)
    assert all("requires login" not in f.snippet for f in result.findings)


def test_clean_sample_has_no_findings():
    result = scanner.run_scan((SAMPLES / "clean.py").read_text(), "clean.py")
    assert result.status == "ok"
    assert result.findings == []


def test_semgrep_errors_fail_closed():
    result = scanner.run_scan('x = (((((\n"""unterminated\n{{{{ ]]]] def class :: @@ !!\n', "broken.py")
    assert result.status == "failed"
    assert result.findings == []


def test_missing_semgrep_binary_fails_closed(monkeypatch):
    monkeypatch.setattr(scanner, "SEMGREP_CMD", "semgrep-does-not-exist")
    result = scanner.run_scan("x = 1\n", "a.py")
    assert result.status == "failed"
    assert result.error
    assert result.findings == []
