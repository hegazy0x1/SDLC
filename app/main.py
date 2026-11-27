"""FastAPI app: API routes and the static dashboard."""
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app import llm, scanner, store
from app.models import ALL_COMPONENTS, Run, Signal, TriageResult
from app.policy import decide

STATIC_DIR = Path(__file__).parent / "static"

MAX_PROMPT_CHARS = 2000
MAX_CODE_BYTES = 100 * 1024
ALLOWED_EXTENSIONS = {".py"}
DEFAULT_FILENAME = "submitted.py"
SIGNAL_TYPES = {"auth_failure_spike", "unusual_access_pattern", "data_exposure_alert"}

WATCHED: set[str] = set()


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init()
    yield


app = FastAPI(title="MAL Secure SDLC Pipeline", lifespan=lifespan)


def _bad(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail=message)


def _read_input(code: str | None, file: UploadFile | None) -> tuple[str, str]:
    """Return (code, filename) from exactly one of the text field or the upload."""
    has_file = file is not None and bool(file.filename)
    if has_file == bool(code):
        raise _bad("Provide either code or a file, not both and not neither.")
    if has_file:
        filename = file.filename
        raw = file.file.read(MAX_CODE_BYTES + 1)
    else:
        filename = DEFAULT_FILENAME
        raw = code.encode("utf-8")
    if Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise _bad("File type not allowed. Only .py files are supported.")
    if len(raw) > MAX_CODE_BYTES:
        raise _bad("Code is larger than 100 KB.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise _bad("Code must be UTF-8 text.")
    if not text.strip():
        raise _bad("Code is empty.")
    return text, filename


@app.get("/api/health")
def health() -> dict:
    """Liveness check."""
    return {"status": "ok"}


@app.post("/api/runs", response_model=Run)
def create_run(
    prompt: str | None = Form(None),
    component: str | None = Form(None),
    code: str | None = Form(None),
    file: UploadFile | None = File(None),
) -> Run:
    """Run the full pipeline on one change and store the result."""
    if not prompt or not prompt.strip():
        raise _bad("Prompt is required.")
    if len(prompt) > MAX_PROMPT_CHARS:
        raise _bad("Prompt is longer than 2000 characters.")
    if component not in ALL_COMPONENTS:
        raise _bad("Unknown component. Use one of: " + ", ".join(ALL_COMPONENTS) + ".")
    text, filename = _read_input(code, file)

    assessment = llm.classify_prompt(prompt)
    scan = scanner.run_scan(text, filename)
    if scan.status == "ok":
        triage = llm.triage_findings(scan.findings, text, component)
    else:
        triage = TriageResult(available=False, error="scan failed")
    decision = decide(scan, assessment, triage, component, WATCHED)

    run = Run(
        id=uuid.uuid4().hex[:8],
        created_at=datetime.now(timezone.utc).isoformat(),
        prompt=prompt,
        filename=Path(filename).name,
        component=component,
        code=text,
        assessment=assessment,
        scan=scan,
        triage=triage,
        decision=decision,
    )
    store.save(run)
    return run


@app.get("/api/runs")
def list_runs() -> list[dict]:
    """List the newest runs."""
    return store.list_runs()


@app.get("/api/runs/{run_id}", response_model=Run)
def get_run(run_id: str) -> Run:
    """Return one run or 404."""
    run = store.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return run


@app.post("/api/runs/{run_id}/signal", response_model=Run)
def add_signal(run_id: str, signal_type: str = Body(..., embed=True, alias="type")) -> Run:
    """Attach a SIMULATED production signal to a run and put its component under watch."""
    if signal_type not in SIGNAL_TYPES:
        raise _bad("Unknown signal type. Use one of: " + ", ".join(sorted(SIGNAL_TYPES)) + ".")
    run = store.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    signal = Signal(
        id=uuid.uuid4().hex[:8],
        type=signal_type,
        created_at=datetime.now(timezone.utc).isoformat(),
        component=run.component,
        simulated=True,
    )
    if not store.append_signal(run_id, signal):
        raise HTTPException(status_code=404, detail="Run not found.")
    WATCHED.add(run.component)
    return store.get(run_id)


@app.get("/")
def index() -> FileResponse:
    """Serve the single-page dashboard."""
    return FileResponse(STATIC_DIR / "index.html")
