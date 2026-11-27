"""Pydantic models and shared constants. The single source of truth for data contracts."""
from enum import Enum
from typing import Literal

from pydantic import BaseModel


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


_RANKS = {Severity.CRITICAL: 4, Severity.HIGH: 3, Severity.MEDIUM: 2, Severity.LOW: 1}


def rank(sev: Severity) -> int:
    """Return the numeric rank of a severity (CRITICAL=4 ... LOW=1)."""
    return _RANKS[Severity(sev)]


class Finding(BaseModel):
    id: str
    rule_id: str
    title: str
    severity: Severity
    cwe: str | None
    line: int
    snippet: str


class ScanResult(BaseModel):
    status: Literal["ok", "failed"]
    error: str | None = None
    findings: list[Finding] = []
    duration_ms: int = 0


class PromptAssessment(BaseModel):
    risk_level: Literal["low", "medium", "high", "critical"]
    categories: list[str]
    rationale: str
    unsafe_excerpts: list[str]
    intake_action: Literal["ALLOW", "FLAG", "REJECT"]
    llm_ok: bool


class TriageItem(BaseModel):
    finding_id: str
    severity: Severity
    cwe: str | None
    islamic_finance_note: str
    remediation: str
    merge_recommendation: Literal["block", "warn", "pass"]
    sharia_review: bool


class TriageResult(BaseModel):
    available: bool
    items: list[TriageItem] = []
    error: str | None = None


class Decision(BaseModel):
    decision: Literal["BLOCK", "WARN", "PASS"]
    reasons: list[str]
    reviewers_required: list[str]
    remediation_brief: str | None
    policy_version: str
    effective_severities: dict[str, Severity]
    ai_downgrades: list[str]


class Signal(BaseModel):
    id: str
    type: str
    created_at: str
    component: str
    simulated: bool = True


class Run(BaseModel):
    id: str
    created_at: str
    prompt: str
    filename: str
    component: str
    code: str
    assessment: PromptAssessment
    scan: ScanResult
    triage: TriageResult
    decision: Decision
    signals: list[Signal] = []


RESTRICTED_COMPONENTS = {"payments", "auth", "kyc", "financing"}
ALL_COMPONENTS = ["payments", "auth", "kyc", "financing", "customer-api", "notifications", "docs"]
