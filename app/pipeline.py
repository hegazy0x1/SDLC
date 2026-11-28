"""The shared pipeline: input checks and classify -> scan -> triage -> decide -> save."""
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app import llm, scanner, store
from app.models import ALL_COMPONENTS, Run, TriageResult
from app.policy import decide

MAX_PROMPT_CHARS = 2000
MAX_CODE_BYTES = 100 * 1024
ALLOWED_EXTENSIONS = {".py"}
DEFAULT_FILENAME = "submitted.py"
SIGNAL_TYPES = {"auth_failure_spike", "unusual_access_pattern", "data_exposure_alert"}


def validate_input(prompt: str | None, component: str | None, raw: bytes, filename: str) -> str:
    """Check prompt, component, extension, size and encoding. Return the code text or raise ValueError."""
    if not prompt or not prompt.strip():
        raise ValueError("Prompt is required.")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise ValueError("Prompt is longer than 2000 characters.")
    if component not in ALL_COMPONENTS:
        raise ValueError("Unknown component. Use one of: " + ", ".join(ALL_COMPONENTS) + ".")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("File type not allowed. Only .py files are supported.")
    if len(raw) > MAX_CODE_BYTES:
        raise ValueError("Code is larger than 100 KB.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("Code must be UTF-8 text.")
    if not text.strip():
        raise ValueError("Code is empty.")
    return text


def run_pipeline(prompt: str, code: str, filename: str, component: str, watched: set[str]) -> Run:
    """Run the full pipeline on already-validated input and store the result."""
    assessment = llm.classify_prompt(prompt)
    scan = scanner.run_scan(code, filename)
    if scan.status == "ok":
        triage = llm.triage_findings(scan.findings, code, component)
    else:
        triage = TriageResult(available=False, error="scan failed")
    decision = decide(scan, assessment, triage, component, watched)

    run = Run(
        id=uuid.uuid4().hex[:8],
        created_at=datetime.now(timezone.utc).isoformat(),
        prompt=prompt,
        filename=Path(filename).name,
        component=component,
        code=code,
        assessment=assessment,
        scan=scan,
        triage=triage,
        decision=decision,
    )
    store.save(run)
    return run
