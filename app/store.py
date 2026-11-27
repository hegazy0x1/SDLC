"""SQLite storage for runs. One table, each Run stored as JSON."""
import json
import sqlite3
from contextlib import closing

from app.models import Run

DB_PATH = "runs.db"


def _connect() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def init() -> None:
    """Create the runs table if it does not exist."""
    with closing(_connect()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, created_at TEXT, data TEXT)")


def save(run: Run) -> None:
    """Insert a new run. Raises if the id already exists (append-only)."""
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO runs (id, created_at, data) VALUES (?, ?, ?)",
            (run.id, run.created_at, run.model_dump_json()),
        )


def get(run_id: str) -> Run | None:
    """Return one run, or None if it does not exist."""
    with closing(_connect()) as conn:
        row = conn.execute("SELECT data FROM runs WHERE id = ?", (run_id,)).fetchone()
    return Run.model_validate_json(row[0]) if row else None


def list_runs() -> list[dict]:
    """Return a summary of the 50 newest runs."""
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT data FROM runs ORDER BY created_at DESC LIMIT 50").fetchall()
    summaries = []
    for (data,) in rows:
        run = json.loads(data)
        summaries.append({
            "id": run["id"],
            "created_at": run["created_at"],
            "component": run["component"],
            "decision": run["decision"]["decision"],
        })
    return summaries
