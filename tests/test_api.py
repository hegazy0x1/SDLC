"""API tests. Real scanner, mocked LLM, temporary database."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import llm, main, store
from app.models import PromptAssessment, TriageResult

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def fake_assessment(prompt: str) -> PromptAssessment:
    return PromptAssessment(
        risk_level="low", categories=[], rationale="", unsafe_excerpts=[], intake_action="ALLOW", llm_ok=True
    )


def fake_triage(findings, code, component) -> TriageResult:
    return TriageResult(available=True, items=[])


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(llm, "classify_prompt", fake_assessment)
    monkeypatch.setattr(llm, "triage_findings", fake_triage)
    monkeypatch.setattr(main, "WATCHED", set())
    with TestClient(main.app) as c:
        yield c


def post_file(client, name: str, component: str = "docs", prompt: str = "add a feature"):
    content = (SAMPLES / name).read_bytes()
    return client.post("/api/runs", data={"prompt": prompt, "component": component},
                       files={"file": (name, content, "text/plain")})


def test_vulnerable_sample_blocks(client):
    r = post_file(client, "vulnerable.py", component="payments")
    assert r.status_code == 200
    body = r.json()
    assert body["scan"]["status"] == "ok"
    assert body["decision"]["decision"] == "BLOCK"
    assert body["decision"]["remediation_brief"]
    assert "component owner" in body["decision"]["reviewers_required"]


def test_clean_sample_passes(client):
    r = post_file(client, "clean.py", component="docs")
    assert r.status_code == 200
    assert r.json()["decision"]["decision"] == "PASS"


def test_bad_component_400(client):
    r = post_file(client, "clean.py", component="not-a-component")
    assert r.status_code == 400


def test_oversized_code_400(client):
    r = client.post("/api/runs", data={"prompt": "p", "component": "docs", "code": "x = 1\n" * 20000})
    assert r.status_code == 400


def test_bad_extension_400(client):
    for name in ("evil.sh", "app.js", "main.go", "x.ts", "A.java"):
        r = client.post("/api/runs", data={"prompt": "p", "component": "docs"},
                        files={"file": (name, b"x = 1", "text/plain")})
        assert r.status_code == 400, name


def test_non_utf8_file_400(client):
    r = client.post("/api/runs", data={"prompt": "p", "component": "docs"},
                    files={"file": ("a.py", b"\xff\xfe\x00bad", "text/plain")})
    assert r.status_code == 400


def test_missing_prompt_and_both_inputs_400(client):
    assert client.post("/api/runs", data={"component": "docs", "code": "x = 1"}).status_code == 400
    r = client.post("/api/runs", data={"prompt": "p", "component": "docs", "code": "x = 1"},
                    files={"file": ("a.py", b"x = 1", "text/plain")})
    assert r.status_code == 400


def test_run_is_stored_and_listed(client):
    run_id = client.post("/api/runs", data={"prompt": "p", "component": "docs", "code": "x = 1\n"}).json()["id"]
    assert client.get(f"/api/runs/{run_id}").json()["id"] == run_id
    listed = client.get("/api/runs").json()
    assert listed[0] == {"id": run_id, "created_at": listed[0]["created_at"], "component": "docs", "decision": "PASS"}
    assert client.get("/api/runs/nope").status_code == 404


def test_scan_failure_blocks_and_skips_triage(client, monkeypatch):
    def must_not_call(findings, code, component):
        raise AssertionError("triage must not run on a failed scan")

    monkeypatch.setattr(llm, "triage_findings", must_not_call)
    monkeypatch.setattr("app.scanner.SEMGREP_CMD", "semgrep-does-not-exist")
    body = client.post("/api/runs", data={"prompt": "p", "component": "docs", "code": "x = 1\n"}).json()
    assert body["scan"]["status"] == "failed"
    assert body["triage"]["available"] is False
    assert body["decision"]["decision"] == "BLOCK"


def test_save_duplicate_id_raises(client):
    import sqlite3

    run_id = client.post("/api/runs", data={"prompt": "p", "component": "docs", "code": "x = 1\n"}).json()["id"]
    run = store.get(run_id)
    with pytest.raises(sqlite3.IntegrityError):
        store.save(run)


def test_signal_puts_component_under_watch(client):
    first = post_file(client, "clean.py", component="payments").json()
    assert "security reviewer" not in first["decision"]["reviewers_required"]
    r = client.post(f"/api/runs/{first['id']}/signal", json={"type": "auth_failure_spike"})
    assert r.status_code == 200
    signals = r.json()["signals"]
    assert len(signals) == 1
    assert signals[0]["type"] == "auth_failure_spike"
    assert signals[0]["component"] == "payments"
    assert signals[0]["simulated"] is True
    assert client.get(f"/api/runs/{first['id']}").json()["signals"] == signals
    second = post_file(client, "clean.py", component="payments").json()
    assert "security reviewer" in second["decision"]["reviewers_required"]


def test_signal_bad_type_400_and_missing_run_404(client):
    run = post_file(client, "clean.py").json()
    assert client.post(f"/api/runs/{run['id']}/signal", json={"type": "nope"}).status_code == 400
    assert client.post("/api/runs/missing1/signal", json={"type": "auth_failure_spike"}).status_code == 404
