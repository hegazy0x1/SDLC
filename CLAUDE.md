# CLAUDE.md

All rules and policies for this project are in AGENT.md (imported below). They apply to every task. If anything here conflicts with AGENT.md, AGENT.md wins. Stop and ask the human.

@AGENT.md

The plan and the ordered tasks are in `PROJECT_PLAN.md` and `AGENT_TASKS.md`. Read them when a task refers to them.

---

## Commands

```bash
source .venv/bin/activate          # ALWAYS first: semgrep is only on PATH inside the venv
pytest -q                          # run after every task, paste the real output
uvicorn app.main:app --reload      # local server on http://localhost:8000
semgrep --validate --config rules/semgrep.yml
```

Tests use a temporary database and never create `runs.db`.

---

## Progress

| Task | Status |
|---|---|
| 1 Skeleton | Done |
| 2 Data contracts | Done |
| 3 Semgrep rules + samples | Done |
| 4 Scanner | Done |
| 5 Policy | Done |
| 6 Prompt classifier | Done |
| 7 Triage | Done |
| 8 Store + API | Done, with follow-up fixes (see below) |
| 9 Dashboard | Done (browser checks pending) |
| 10 Production signal | Next |
| 11 Deploy + README | To do |
| 12 Architecture draft | To do |

Update this table at the end of each task, and change nothing else in this file unless the human asks.

---

## Decisions made so far (already reflected in AGENT.md)

- **Task 4:** running tests requires the active venv; this goes in the README in Task 11. A non-empty Semgrep `errors` list means the scan failed.
- **Task 6:** stored and displayed error text holds the exception type only. Logs hold the exception type and status code only. Wrapper tags are escaped with `_escape_tags()`.
- **Task 7:** the reply is the `{"items": [...]}` wrapper. Severity and recommendation are normalized (case and spaces) before validation. One invalid item makes triage unavailable.
  - Follow-up (Task 9 testing on Groq): a `null` `islamic_finance_note` becomes `""` before validation; the triage prompt also asks for `""`. Other fields stay strict.
- **Task 8 follow-up (apply if not done yet):**
  - Accept `.py` only, because the rules are Python-only. Pasted code is scanned as `submitted.py`.
  - `store.save` uses a plain `INSERT`, and a duplicate id raises an error.
- **Task 10 (upcoming):** the signal endpoint must use `store.append_signal(run_id, signal)`, a single UPDATE. It must never call `save()` again.
- **Bank name:** MAL. The `defa_severity` field keeps its name.
- **README limitations to include:** scanning covers Python only; SQLite resets on redeploy; code generation and production signals are simulated.
