"""Streamlit live demo. Uses the same pipeline as the FastAPI app (app/pipeline.py).

Untrusted data (prompt, code, findings, LLM text) is shown with st.text, st.code or
st.dataframe only, never as markdown or HTML.
"""
import os
import uuid
from datetime import datetime, timezone

import streamlit as st

for _key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
    if not os.environ.get(_key):
        try:
            os.environ[_key] = str(st.secrets[_key])
        except Exception:  # no secrets file or key missing: the LLM stage fails closed
            pass

from app import store  # noqa: E402
from app.models import ALL_COMPONENTS, Run, Signal  # noqa: E402
from app.pipeline import (  # noqa: E402
    DEFAULT_FILENAME, MAX_CODE_BYTES, MAX_PROMPT_CHARS, SIGNAL_TYPES, run_pipeline, validate_input,
)

BOXES = {"red": st.error, "amber": st.warning, "green": st.success, "grey": st.info}


@st.cache_resource
def watched() -> set[str]:
    """One WATCHED set shared by every session in this server process."""
    return set()


@st.cache_resource
def init_store() -> bool:
    """Create the runs table once per server process."""
    store.init()
    return True


def stages(run: Run) -> list[tuple[str, str, str]]:
    """Return (stage, color, status) for the six stages, same rules as the dashboard."""
    a, scan, d = run.assessment, run.scan, run.decision
    sevs = {f.severity.value for f in scan.findings}
    intake = {"REJECT": "red", "FLAG": "amber"}.get(a.intake_action, "green")
    if scan.status == "failed" or sevs & {"CRITICAL", "HIGH"}:
        scan_color = "red"
    else:
        scan_color = "amber" if "MEDIUM" in sevs else "green"
    triage = "grey" if scan.status == "failed" else ("green" if run.triage.available else "amber")
    triage_text = "skipped" if scan.status == "failed" else ("available" if run.triage.available else "unavailable")
    return [
        ("Prompt Intake", intake, a.intake_action),
        ("Code Input", "green", "received"),
        ("Security Scan", scan_color, "FAILED" if scan.status == "failed" else f"{len(scan.findings)} finding(s)"),
        ("AI Triage", triage, triage_text),
        ("Merge Decision", {"BLOCK": "red", "WARN": "amber"}.get(d.decision, "green"), d.decision),
        ("Production Signal", "amber" if run.signals else "grey",
         f"{len(run.signals)} SIMULATED" if run.signals else "none"),
    ]


def text_list(items: list[str]) -> None:
    """Show a list of strings as plain text, or 'None.'."""
    st.text("\n".join("- " + i for i in items) if items else "None.")


def show_run(run: Run) -> None:
    """Render one run: stages, assessment, findings, triage, decision, signals."""
    st.subheader("Pipeline")
    for col, (name, color, status) in zip(st.columns(6), stages(run)):
        with col:
            BOXES[color](f"{name}: {status}")
    st.text(f"Run {run.id} · {run.component} · {run.filename} · {run.created_at}")

    a = run.assessment
    st.subheader("Prompt assessment")
    if not a.llm_ok:
        st.error("Classifier unavailable — prompt flagged for security review.")
    st.text(f"Prompt: {run.prompt}\nRisk level: {a.risk_level}\nIntake action: {a.intake_action}\n"
            f"Categories: {', '.join(a.categories) or 'none'}\nRationale: {a.rationale}")

    st.subheader("Security scan findings")
    if run.scan.status == "failed":
        st.error("SCAN FAILED")
        st.text(run.scan.error or "unknown error")
    if run.scan.findings:
        st.dataframe([{"ID": f.id, "Severity": f.severity.value, "Rule": f.rule_id, "CWE": f.cwe,
                       "Line": f.line, "Title": f.title} for f in run.scan.findings], hide_index=True)
    elif run.scan.status == "ok":
        st.text("No findings.")
    st.text(f"Scan time: {run.scan.duration_ms} ms")

    st.subheader("AI triage (advisory)")
    t = run.triage
    if not t.available:
        st.error("Triage unavailable. Scanner severity is used and a security reviewer is required.")
        st.text(t.error or "")
    elif not t.items:
        st.text("Nothing to triage.")
    for i in t.items:
        st.text(f"Finding {i.finding_id} — AI severity {i.severity.value}, CWE {i.cwe}, "
                f"AI recommendation: {i.merge_recommendation}, Sharia review flag: {i.sharia_review}\n"
                f"Islamic finance note: {i.islamic_finance_note or '-'}\nRemediation: {i.remediation}")
    if t.items:
        st.caption("The AI recommendation is shown for information only. The merge decision is made by policy code.")

    d = run.decision
    st.subheader("Merge decision")
    {"BLOCK": st.error, "WARN": st.warning, "PASS": st.success}[d.decision](d.decision)
    st.text("Reasons:")
    text_list(d.reasons)
    st.text("Reviewers required:")
    text_list(d.reviewers_required)
    st.text("AI downgrades (ignored by policy):")
    text_list(d.ai_downgrades)
    st.text(f"Policy version {d.policy_version}")
    if d.remediation_brief:
        st.text("Remediation brief:")
        st.code(d.remediation_brief, language=None)

    st.subheader("Simulate production signal")
    st.caption("Signals are SIMULATED. There is no real production integration.")
    if run.signals:
        st.dataframe([{"": "SIMULATED", "Time": s.created_at, "Type": s.type} for s in run.signals],
                     hide_index=True)
        st.warning("This component is under watch: new runs require security review.")
    signal_type = st.selectbox("Signal type", sorted(SIGNAL_TYPES), key="signal_type")
    if st.button("Simulate production signal"):
        signal = Signal(id=uuid.uuid4().hex[:8], type=signal_type, component=run.component,
                        created_at=datetime.now(timezone.utc).isoformat(), simulated=True)
        if store.append_signal(run.id, signal):
            watched().add(run.component)
            st.rerun()
        st.error("Run not found.")


st.set_page_config(page_title="MAL Secure SDLC Pipeline")
init_store()
st.title("MAL Secure SDLC Pipeline")
st.warning("Demo only — do not paste real customer data or real secrets.")
st.caption("Code generation and production signals are simulated. Scanning covers Python only.")

with st.form("run_form"):
    prompt = st.text_area("Prompt", max_chars=MAX_PROMPT_CHARS)
    code = st.text_area("Simulated AI-generated code", height=250)
    upload = st.file_uploader("Or upload a .py file instead", type=["py"])
    component = st.selectbox("Component", ALL_COMPONENTS)
    submitted = st.form_submit_button("Run")

if submitted:
    if (upload is not None) == bool(code):
        st.error("Provide either code or a file, not both and not neither.")
    else:
        raw, filename = ((upload.read(MAX_CODE_BYTES + 1), upload.name) if upload is not None
                         else (code.encode("utf-8"), DEFAULT_FILENAME))
        try:
            text = validate_input(prompt, component, raw, filename)
        except ValueError as exc:
            st.error(str(exc))
        else:
            with st.spinner("Running pipeline..."):
                st.session_state["run_id"] = run_pipeline(prompt, text, filename, component, watched()).id

if "run_id" in st.session_state:
    current = store.get(st.session_state["run_id"])
    if current is not None:
        show_run(current)
