"""FastAPI app: API routes and the static dashboard."""
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app import store
from app.models import Run, Signal
from app.pipeline import DEFAULT_FILENAME, MAX_CODE_BYTES, SIGNAL_TYPES, run_pipeline, validate_input

STATIC_DIR = Path(__file__).parent / "static"

WATCHED: set[str] = set()


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init()
    yield


app = FastAPI(title="MAL Secure SDLC Pipeline", lifespan=lifespan)


def _bad(message: str) -> HTTPException:
    return HTTPException(status_code=400, detail=message)


def _read_input(code: str | None, file: UploadFile | None) -> tuple[bytes, str]:
    """Return (raw bytes, filename) from exactly one of the text field or the upload."""
    has_file = file is not None and bool(file.filename)
    if has_file == bool(code):
        raise _bad("Provide either code or a file, not both and not neither.")
    if has_file:
        return file.file.read(MAX_CODE_BYTES + 1), file.filename
    return code.encode("utf-8"), DEFAULT_FILENAME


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
    raw, filename = _read_input(code, file)
    try:
        text = validate_input(prompt, component, raw, filename)
    except ValueError as exc:
        raise _bad(str(exc))
    return run_pipeline(prompt, text, filename, component, WATCHED)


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
