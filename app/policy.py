"""Deterministic merge policy. The LLM advises; this module decides."""
from app.models import (
    RESTRICTED_COMPONENTS,
    Decision,
    PromptAssessment,
    ScanResult,
    Severity,
    TriageResult,
    rank,
)

POLICY_VERSION = "1.1"

SECURITY = "security reviewer"
OWNER = "component owner"
SHARIA = "Sharia compliance reviewer"

GENERIC_FIXES = {
    "hardcoded-secret": "Remove the secret from code and load it from an environment variable or secret manager.",
    "jwt-no-verify": "Always verify JWT signatures with the expected key and algorithm.",
    "sql-string-build": "Use parameterized queries instead of building SQL with strings.",
    "tls-verify-disabled": "Keep TLS certificate verification enabled.",
    "uae-iban-literal": "Remove the IBAN from code; use test fixtures or masked values.",
    "emirates-id-literal": "Remove the Emirates ID from code; use test fixtures or masked values.",
    "pii-in-logs": "Do not log personal data; log an opaque ID or a masked value.",
    "float-for-money": "Use Decimal (or integer minor units) for money amounts.",
}
DEFAULT_FIX = "Review the flagged code and apply the secure coding fix for this weakness."


def decide(
    scan: ScanResult,
    assessment: PromptAssessment,
    triage: TriageResult,
    component: str,
    watched_components: set[str],
) -> Decision:
    """Return the merge decision. Never reads the LLM's merge_recommendation."""
    ai_items = {t.finding_id: t for t in triage.items} if triage.available else {}

    # Step 1: ratchet. AI can raise severity, never lower it.
    effective: dict[str, Severity] = {}
    downgrades: list[str] = []
    for f in scan.findings:
        sev = f.severity
        ai = ai_items.get(f.id)
        if ai is not None:
            if rank(ai.severity) > rank(sev):
                sev = ai.severity
            elif rank(ai.severity) < rank(sev):
                downgrades.append(
                    f"{f.id}: AI suggested {ai.severity.value}, ignored (scanner {f.severity.value})"
                )
        effective[f.id] = sev

    blocking = [f for f in scan.findings if rank(effective[f.id]) >= rank(Severity.HIGH)]
    medium = [f for f in scan.findings if effective[f.id] == Severity.MEDIUM]

    # Step 2: decision, first match wins.
    reasons: list[str] = []
    if scan.status == "failed":
        decision = "BLOCK"
        reasons.append("Scan failed – evidence incomplete")
    elif blocking:
        decision = "BLOCK"
        listed = ", ".join(f"{f.id} {f.rule_id} ({effective[f.id].value})" for f in blocking)
        reasons.append(f"High or critical findings: {listed}")
    elif assessment.intake_action == "REJECT":
        decision = "BLOCK"
        reasons.append("Prompt rejected at intake")
    elif medium:
        decision = "WARN"
        listed = ", ".join(f"{f.id} {f.rule_id}" for f in medium)
        reasons.append(f"Medium findings: {listed}")
    else:
        decision = "PASS"
        reasons.append("No blocking findings")

    # Step 3: reviewer flags. These never soften a BLOCK.
    reviewers: list[str] = []

    def need(reviewer: str) -> None:
        if reviewer not in reviewers:
            reviewers.append(reviewer)

    if assessment.intake_action == "FLAG" and not blocking:
        need(SECURITY)
        if decision == "PASS":
            decision = "WARN"
            reasons.append("Prompt flagged at intake")
    if component in RESTRICTED_COMPONENTS:
        need(OWNER)
    if any(t.sharia_review for t in ai_items.values()):
        need(SHARIA)
    if component == "financing":
        need(SHARIA)
    if not triage.available:
        need(SECURITY)
    if not assessment.llm_ok:
        need(SECURITY)
    if component in watched_components:
        need(SECURITY)
        reasons.append("Component under watch after production signal")

    # Step 4: every BLOCK gets a remediation brief, even without the LLM.
    brief = None
    if decision == "BLOCK":
        lines = ["Merge blocked."] + [f"- {r}" for r in reasons]
        for f in blocking:
            ai = ai_items.get(f.id)
            fix = ai.remediation if ai and ai.remediation.strip() else GENERIC_FIXES.get(f.rule_id, DEFAULT_FIX)
            lines.append(f"* {f.title} (line {f.line}, {f.cwe or 'no CWE'}, rule {f.rule_id}): {fix}")
        lines.append("Fix the issues and submit a new run.")
        brief = "\n".join(lines)

    return Decision(
        decision=decision,
        reasons=reasons,
        reviewers_required=reviewers,
        remediation_brief=brief,
        policy_version=POLICY_VERSION,
        effective_severities=effective,
        ai_downgrades=downgrades,
    )
