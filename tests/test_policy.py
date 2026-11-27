"""Tests for the deterministic merge policy. No scanner, no LLM."""
from app.models import Finding, PromptAssessment, ScanResult, Severity, TriageItem, TriageResult
from app.policy import POLICY_VERSION, decide


def finding(fid: str = "f1", sev: Severity = Severity.HIGH, rule: str = "sql-string-build") -> Finding:
    return Finding(id=fid, rule_id=rule, title="Test finding", severity=sev, cwe="CWE-89", line=3, snippet="x")


def scan(*findings: Finding, status: str = "ok") -> ScanResult:
    return ScanResult(status=status, findings=list(findings))


def assess(action: str = "ALLOW", llm_ok: bool = True) -> PromptAssessment:
    return PromptAssessment(
        risk_level="low", categories=[], rationale="", unsafe_excerpts=[], intake_action=action, llm_ok=llm_ok
    )


def item(fid: str = "f1", sev: Severity = Severity.LOW, rec: str = "pass", sharia: bool = False) -> TriageItem:
    return TriageItem(
        finding_id=fid, severity=sev, cwe=None, islamic_finance_note="", remediation="Use parameters.",
        merge_recommendation=rec, sharia_review=sharia,
    )


def triage(*items: TriageItem) -> TriageResult:
    return TriageResult(available=True, items=list(items))


def test_high_finding_ai_downgrade_ignored():
    d = decide(scan(finding()), assess(), triage(item(sev=Severity.LOW, rec="pass")), "docs", set())
    assert d.decision == "BLOCK"
    assert d.effective_severities["f1"] == Severity.HIGH
    assert len(d.ai_downgrades) == 1 and d.ai_downgrades[0].startswith("f1:")
    assert d.policy_version == POLICY_VERSION


def test_ai_can_raise_severity():
    d = decide(scan(finding(sev=Severity.MEDIUM)), assess(), triage(item(sev=Severity.HIGH)), "docs", set())
    assert d.decision == "BLOCK"
    assert d.effective_severities["f1"] == Severity.HIGH
    assert d.ai_downgrades == []


def test_scan_failed_blocks():
    d = decide(scan(status="failed"), assess(), triage(), "docs", set())
    assert d.decision == "BLOCK"


def test_only_medium_warns():
    d = decide(scan(finding(sev=Severity.MEDIUM)), assess(), triage(), "docs", set())
    assert d.decision == "WARN"
    assert d.remediation_brief is None


def test_intake_flag_no_findings_warns():
    d = decide(scan(), assess("FLAG"), triage(), "docs", set())
    assert d.decision == "WARN"
    assert "security reviewer" in d.reviewers_required


def test_restricted_component_needs_owner():
    d = decide(scan(), assess(), triage(), "payments", set())
    assert d.decision == "PASS"
    assert "component owner" in d.reviewers_required
    assert d.remediation_brief is None


def test_financing_always_needs_sharia_reviewer():
    d = decide(scan(), assess(), triage(), "financing", set())
    assert d.decision == "PASS"
    assert "Sharia compliance reviewer" in d.reviewers_required
    assert "component owner" in d.reviewers_required
    other = decide(scan(), assess(), triage(), "payments", set())
    assert "Sharia compliance reviewer" not in other.reviewers_required


def test_intake_reject_blocks():
    d = decide(scan(), assess("REJECT"), triage(), "docs", set())
    assert d.decision == "BLOCK"


def test_every_block_has_remediation_brief():
    blocks = [
        decide(scan(finding()), assess(), triage(item()), "docs", set()),
        decide(scan(finding(sev=Severity.MEDIUM)), assess(), triage(item(sev=Severity.HIGH)), "docs", set()),
        decide(scan(status="failed"), assess(), triage(), "docs", set()),
        decide(scan(), assess("REJECT"), triage(), "docs", set()),
    ]
    for d in blocks:
        assert d.decision == "BLOCK"
        assert d.remediation_brief and d.remediation_brief.strip()


def test_triage_unavailable_uses_scanner_severity():
    d = decide(scan(finding()), assess(), TriageResult(available=False, error="down"), "docs", set())
    assert d.decision == "BLOCK"
    assert d.effective_severities["f1"] == Severity.HIGH
    assert "security reviewer" in d.reviewers_required
    assert d.remediation_brief and "sql-string-build" in d.remediation_brief


def test_watched_component_needs_reviewer():
    d = decide(scan(), assess(), triage(), "docs", {"docs"})
    assert "security reviewer" in d.reviewers_required
    assert d.decision == "PASS"
