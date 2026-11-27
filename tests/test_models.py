from app.models import (
    ALL_COMPONENTS,
    RESTRICTED_COMPONENTS,
    Decision,
    Finding,
    PromptAssessment,
    Run,
    ScanResult,
    Severity,
    Signal,
    TriageItem,
    TriageResult,
    rank,
)


def test_rank_order():
    assert [rank(s) for s in (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW)] == [4, 3, 2, 1]


def test_constants():
    assert RESTRICTED_COMPONENTS <= set(ALL_COMPONENTS)


def test_build_one_of_each():
    finding = Finding(id="f1", rule_id="r1", title="SQL injection", severity="HIGH",
                      cwe="CWE-89", line=3, snippet="cur.execute(q)")
    scan = ScanResult(status="ok", findings=[finding], duration_ms=12)
    assessment = PromptAssessment(risk_level="low", categories=[], rationale="ok",
                                  unsafe_excerpts=[], intake_action="ALLOW", llm_ok=True)
    item = TriageItem(finding_id="f1", severity=Severity.HIGH, cwe="CWE-89", islamic_finance_note="",
                      remediation="Use parameters.", merge_recommendation="block", sharia_review=False)
    triage = TriageResult(available=True, items=[item])
    decision = Decision(decision="BLOCK", reasons=["HIGH finding"], reviewers_required=[],
                        remediation_brief="Fix f1.", policy_version="1.0",
                        effective_severities={"f1": "HIGH"}, ai_downgrades=[])
    signal = Signal(id="s1", type="anomaly", created_at="2026-01-01T00:00:00Z", component="payments")
    run = Run(id="r1", created_at="2026-01-01T00:00:00Z", prompt="p", filename="a.py",
              component="payments", code="x = 1", assessment=assessment, scan=scan,
              triage=triage, decision=decision, signals=[signal])

    assert finding.severity is Severity.HIGH
    assert decision.effective_severities["f1"] is Severity.HIGH
    assert signal.simulated is True
    assert ScanResult(status="failed").findings == []
    assert run.scan.findings[0].id == "f1"
