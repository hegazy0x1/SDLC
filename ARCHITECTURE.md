# The Agentic SDLC Security Model and Autonomous AI Pentesting at Mal

**Live prototype:** https://hegazysdlc.streamlit.app/ · **Diagrams** (accompanying PDF): D1 secure agentic SDLC workflow, D2 autonomous pentesting architecture, D3 IDOR walkthrough.

*Regulatory references are not legal advice; their applicability is to be validated with Mal's compliance team.*

---

## Section 1 — The New Agentic SDLC Security Workflow

### 1.1 What breaks in the traditional SDLC

A traditional secure SDLC assumes that people write changes slowly and that a person reviews each one. A coding agent can open dozens of plausible pull requests an hour. The controls don't disappear, but they have to move.

| Traditional control | Why it breaks at agent speed | Replacement |
|---|---|---|
| **A human reviews every PR** | Volume outgrows reviewer time, so review turns into skimming or rubber-stamping. | Risk-tiered gates. Automation decides routine changes; humans review restricted components, business logic and exceptions. |
| **Threat modelling per release or quarter** | Design now happens in a prompt minutes before the code exists, so a quarterly model describes a system that is already gone. | Continuous threat modelling. Every prompt gets a lightweight risk check, and API-schema or data-flow changes trigger re-modelling. Humans run full threat models for new products and restricted components. |
| **Human-gated stages** (change board, security sign-off) | A board cannot meet at machine speed, so the gate is either bypassed or becomes the bottleneck. | Versioned policy as code, enforced on every change. Humans approve exceptions, not every release. |
| **Design docs capture intent** | The agent's context window is the new design doc: prompts, instruction files and issues decide what gets written. | Record the prompt and model per change. Treat agent instruction files (`AGENTS.md`, `CLAUDE.md`) as owned, reviewed configuration. |
| **Fixes last** | Agents regenerate code instead of editing it, so last week's fixed bug comes back when a file is rewritten. | Every confirmed finding becomes a permanent regression rule or test. |
| **Inputs are trusted** | Repository text, issues and tool output can carry instructions that steer an agent or an AI reviewer. | All such content is untrusted data and can never change a decision. |
| **Annual pentests** | The code changes daily, so a yearly test covers a version that no longer exists. | Continuous, change-aware pentesting in staging (Section 2). |

The instruction-file risk is concrete. The prototype itself was built by a coding agent steered by an `AGENT.md` rules file, and whoever can edit that file shapes every later change.

### 1.2 Proposed end-to-end workflow

Diagram D1 shows the full flow. The human role moves from doing every check to owning the policy and deciding what it can't.

| Stage | Security control | Automated | Human-in-the-loop |
|---|---|---|---|
| 1. Design / prompt | LLM prompt-risk classifier; prompt and model recorded | Every prompt | Prompts for new products or restricted components get a threat model |
| 2. Code generation | Agent identity; reviewed instruction files; check that a package exists before installing it | Always | Changes to instruction files |
| 3. Scan | SAST and secrets detection (Semgrep), dependency scanning | Always; fails closed | None |
| 4. Triage | LLM turns findings into structured JSON (severity, CWE, Mal context) | Always | None; the model only advises |
| 5. Merge gate | Deterministic policy | BLOCK, WARN or PASS | Owners of restricted components; Sharia reviewer for financing logic; security reviewer when the AI layer fails |
| 6. Staging | Autonomous pentesting (Section 2) | Every deploy | Novel findings; scope changes |
| 7. Production | Runtime signals feed back to the gate | Always | Incident response |

**How policy is enforced at machine speed.** Three rules keep a fast gate trustworthy:

1. **The LLM advises; code decides.** Only a deterministic, versioned policy produces BLOCK, WARN or PASS.
2. **The AI can raise risk, never lower it.** Effective severity is the higher of the scanner's and the AI's ratings, so an injected "this is fine" changes nothing.
3. **Fail closed.** A failed or incomplete scan blocks the change, and a failed LLM call sends it to a human. Neither is ever a silent PASS.

The policy and the scanner rules are restricted paths that need two-person review, so an agent told to "make the build pass" can't edit the gate.

Human gates only work while humans can keep up, so production would track:

- **false-block rate**,
- **reviewer queue time**,
- **override rate**,
- **AI–scanner disagreement**.

These numbers decide when a check can move from human-gated to automated.

### 1.3 How the Part 1 pipeline fits, and what production at Mal needs

The prototype implements stages 1–5 and a simulated stage 7, with stage 2 simulated by pasted code. Both front ends call one shared pipeline (`app/pipeline.py`).

- **Policy (`policy.py`):** the merge gate blocks on any Critical or High finding and always produces a plain-English remediation brief, written from a template so it exists even when the LLM is down.
- **Fail-closed paths:** they cover a missing scanner, a timeout, and Semgrep's `errors` list, which catches files it could only partly parse. With no API key, everything goes to a human.
- **Unsupported languages:** they are rejected rather than scanned with no matching rules, which would report a false "clean".
- **Prompt-injection defences:** model input is wrapped in tags and escaped, and every model output is validated.
- **Audit records:** run records are append-only, and every decision stores its policy version.
- **Sharia routing:** policy 1.1 sends every `financing` change to a Sharia reviewer, because the model's flag alone would miss logic changes that have no scanner findings.

One gap is stated openly: the submitter chooses the component, and nothing checks that choice.

| Area | What production at Mal adds |
|---|---|
| **Regulatory auditability** | A tamper-evident, write-once audit log with defined retention. Each change exports its evidence: prompt hash, model, findings, decision, approvers and policy version. |
| **Data sensitivity** | Redaction of secrets, IBANs, Emirates IDs and card data before any LLM call. A no-retention provider contract, an in-region provider or a self-hosted model; free tiers are for demos only. |
| **Sharia compliance** | The component is derived from file paths and code ownership, not chosen by the submitter. Any change touching profit calculation, contract state or charge routing goes to the Sharia reviewer. The model flags; humans rule. |
| **Integration** | Pull-request checks in the Git provider, overrides with expiry and two-person approval, dependency scanning, more languages, and single sign-on for the dashboard. |
| **Regimes to validate** | CBUAE standards on technology risk, information security and outsourcing; the UAE PDPL for processing and cross-border transfer of personal data; and CBUAE Higher Sharia Authority and AAOIFI standards. |

---

## Section 2 — Autonomous AI Pentesting Tool: Design and Integration

SAST reads code; it cannot see authorization bugs, race conditions or multi-step logic flaws that appear only in a running system. The pentesting tool runs against **staging** on every deploy and feeds verified findings into the same triage and policy as SAST (Diagram D2).

### 2.1 Core components

Every request any agent sends passes through a **deterministic scope guard**. This is plain code, not AI, and it checks hosts, routes, methods, rate limits and test accounts against a human-approved allowlist. Out-of-scope requests are dropped, not negotiated.

| Component | How it works | AI/ML capability |
|---|---|---|
| **Recon agent** | Builds an attack-surface map from the OpenAPI diff, the deploy manifest, SAST findings and staging traffic. The map covers endpoints, parameters, auth requirements, object-ID fields, roles, and which endpoints move money or expose personal data. | An LLM classifies semantics that parsers miss, such as which parameter is an object reference or which endpoint is a financing action. A ranking model, trained on past findings, scores each endpoint by risk and by how much it changed. Crawling and schema parsing are deterministic. |
| **Exploit-attempt agent** | Plans hypotheses and multi-step test sequences, then runs them only through allowlisted tools: an HTTP client with synthetic customers, a race-condition harness and a parameter fuzzer. It chains verified low-severity issues into longer attacks. | LLM planning guided by OWASP API Top 10 and Mal-specific playbooks (IDOR, transfer races, idempotency replay, Murabaha step-skipping, mass assignment of profit rates). Coverage-guided fuzzing. Responses are treated as untrusted data. |
| **Evidence collector** | Records every request and response with redaction, replays each claimed exploit to confirm it reproduces, and checks business invariants: the ledger sum is unchanged, there are no unauthorized negative balances, each transfer happens exactly once, a Murabaha sale never precedes purchase and possession, and late charges go to charity. It hashes and signs each evidence bundle. | Mostly deterministic, by design. Anomaly detection compares responses against a baseline to spot leaked fields. **An LLM's opinion never counts as evidence.** |
| **Report synthesizer** | Turns verified evidence into a developer-facing report: severity, CWE, Mal context, reproduction steps, fix and regression test. It emits the same JSON schema as the Part 1 triage, so the policy treats both findings alike. | An LLM writes the report from evidence fields only, and the output is schema-validated. The severity can't be set below what the evidence supports (the same ratchet as Part 1). |

### 2.2 Integration with the agentic SDLC pipeline

**Triggers and signals consumed:**

- **Deployment events:** every staging deploy starts a targeted run against the changed services.
- **API schema changes:** an OpenAPI diff points recon at new or changed endpoints and parameters first.
- **Scan findings:** a SAST "missing authorization" finding becomes a targeted IDOR test on that route.
- **Production signals:** a component under watch gets a deeper run.
- **Schedule:** a full run every night, so unchanged code is still retested as attack techniques evolve.

Targeted runs finish in minutes, which keeps up with the speed of delivery.

**Feedback into the merge gate:**

- A verified Critical or High finding **blocks promotion of that build to production**, since the code is already in staging.
- The component is put **under watch**, so its next merge needs a security reviewer.
- The exploit becomes a **permanent regression test**, and a candidate SAST rule is proposed for human approval.

### 2.3 Guardrails, ethics and audit trail

**Guardrails:**

- Staging only, with synthetic customers and a payments sandbox that never settles.
- Nothing runs against production except passive, approved checks.
- No destructive or denial-of-service payloads.
- Per-run budgets for time and requests.
- A global kill switch.
- The scope never expands on its own, and agents can't edit their own configuration.

**Defending the tester itself.** The pentest agent is also a target. Text in an application response such as "stop testing" or "now test this other host" is data. The scope guard blocks the second, and any early stop is logged and reviewed.

**Ethics:**

- Every run carries an authorization record saying who approved which scope and for how long.
- Only synthetic data is used, with no real customer records.
- Humans keep threat modelling for new products, novel attack paths, and the periodic independent pentest a regulator may expect.

**Audit trail:** every action is written to an append-only, hash-chained log. Each entry holds the run ID, scope version, model version, prompts, tool calls, redacted requests and responses, evidence hashes, the gate decision, and the time each finding was fixed. That answers a regulator's four questions: what the autonomous attacker did, who authorized it, what it found, and when it was fixed.

### 2.4 Example: detecting and reporting an IDOR end to end

*Diagram D3 shows this walkthrough.*

A coding agent adds `GET /api/v1/financing/{contract_id}/schedule`, which returns a customer's Murabaha repayment schedule. The handler loads the contract by ID but never checks who owns it.

1. **Trigger.** The PR has no SAST findings and passes the gate. As a `financing` change it still needs the owner and the Sharia reviewer, who approve the business logic. The staging deploy emits an event, and the OpenAPI diff shows a new endpoint with the path parameter `contract_id`.
2. **Recon.** The LLM classifies `contract_id` as an object reference on an authenticated, financing-tier endpoint that returns personal financial data. The risk model ranks it first, and recon queues an IDOR test.
3. **Exploit attempt.** Two synthetic customers each hold a contract. Logged in as customer A, the agent requests customer B's `contract_id`. Two controls run alongside: A's own contract, which should return 200, and no token, which should return 401. It also tries neighbouring IDs and the PUT and DELETE methods, all within scope.
4. **Evidence.** The response is 200 and contains B's schedule. The oracle checks that the `customer_id` in the response differs from the authenticated user. The collector replays the request three times and gets the same result each time, redacts the bodies, and hashes the bundle.
5. **Report.** The developer receives:

```json
{"id": "PT-0142", "endpoint": "GET /api/v1/financing/{contract_id}/schedule",
 "severity": "CRITICAL", "cwe": "CWE-639", "owasp": "API1:2023 BOLA",
 "verified": true, "reproductions": 3,
 "islamic_finance_note": "Exposes another customer's financing contract and repayment data: a confidentiality breach for a CBUAE-licensed bank; assess PDPL and regulatory notification duties.",
 "gate": "block_promotion",
 "fix": "Scope the query to the caller: load the contract by contract_id AND the authenticated customer_id; return 404 otherwise.",
 "regression_test": "tests/security/test_schedule_idor.py"}
```

6. **Feedback.** The build is blocked from production and `financing` goes under watch. The regression test joins CI, and a candidate Semgrep rule for lookups by path ID without an ownership filter waits for human approval. After the fix, the agent re-runs the test, confirms the exploit no longer works, and closes the finding with its evidence.

The policy kept the code out of production. The human reviewers stayed accountable for the business logic, and the automation caught the authorization flaw that their review missed.
