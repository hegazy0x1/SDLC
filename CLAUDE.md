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
streamlit run streamlit_app.py     # Streamlit live demo on http://localhost:8501 (export LLM_* from .env first)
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
| 9 Dashboard | Done |
| 10 Production signal | Done |
| 11 Deploy + README | Done: live on Streamlit Community Cloud (https://hegazysdlc.streamlit.app/), checked end to end 2026-11-28. Render deploy canceled; Dockerfile/render.yaml kept as an optional path. README screenshot still pending |
| 12 Architecture draft | Human rewrite committed (`37d6e1c`): ~2,300 words, within the 3,500 target; diagrams D1–D3 and `Docs/Mal_Architecture*.pdf` |
| Streamlit live demo (extra, approved) | Done: merged (`a0096a6`), pushed, live and checked on Streamlit Community Cloud |

Update this table at the end of each task, and change nothing else in this file unless the human asks.

---

## Decisions made so far (already reflected in AGENT.md)

- **Task 4:** running tests requires the active venv; this goes in the README in Task 11. A non-empty Semgrep `errors` list means the scan failed.
- **Task 6:** stored and displayed error text holds the exception type only. Logs hold the exception type and status code only. Wrapper tags are escaped with `_escape_tags()`.
- **Task 7:** the reply is the `{"items": [...]}` wrapper. Severity and recommendation are normalized (case and spaces) before validation. One invalid item makes triage unavailable.
  - Follow-up (Task 9 testing on Groq): a `null` `islamic_finance_note` becomes `""` before validation; the triage prompt also asks for `""`. Other fields stay strict.
- **Task 8 follow-up (done):**
  - Accept `.py` only, because the rules are Python-only. Pasted code is scanned as `submitted.py`.
  - `store.save` uses a plain `INSERT`, and a duplicate id raises an error.
- **Task 10 (done):** the signal endpoint must use `store.append_signal(run_id, signal)`, a single UPDATE. It must never call `save()` again.
- **Bank name:** MAL. The severity field is `mal_severity`.
- **README limitations to include:** scanning covers Python only; SQLite resets on redeploy; code generation and production signals are simulated.
- **Policy 1.1:** component `financing` always requires the Sharia compliance reviewer, even with no findings (closes the gap where triage never runs on code without scanner findings). `POLICY_VERSION = "1.1"`; AGENT.md P4 and P9 updated.
- **DEFA dropped:** no DEFA references anywhere; only "MAL" and `mal_severity`.
- **Render: canceled (2026-11-28).** The Render deployment was never created. `Dockerfile` and `render.yaml` stay in the repo as an optional path (AGENT.md §3 lists them); `Docs/DEPLOY_PLAYBOOK.md` is marked "Not in use" and kept for reference.
- **Streamlit live demo (approved exception, in AGENT.md §3, §4, §9):** Streamlit is allowed for the live-demo deployment only; the FastAPI app and `index.html` stay the main app.
  - Live at https://hegazysdlc.streamlit.app/ (Streamlit Community Cloud, main file `streamlit_app.py`, Python 3.11). `LLM_*` values are in the app's Secrets settings as top-level TOML keys, never in the repo. Every push to `master` redeploys it and clears its run history and watch list.
  - Both front ends share `app/pipeline.py`: `validate_input()` and `run_pipeline()`. Input checks live there; `main.py` only reads the form/upload.
  - `streamlit_app.py`: WATCHED via `st.cache_resource`, signals via `store.append_signal`, untrusted text via `st.text`/`st.code`/`st.dataframe` only, no `unsafe_allow_html`.
  - `scanner.py` finds Semgrep on `PATH`, else next to `sys.executable`; otherwise fail closed.
  - `streamlit==1.67.0` pinned; `.streamlit/secrets.toml` is in `.gitignore`.
  - The signal on the live app is the functional proof that `json_insert` works on the host's SQLite.
  - Rollback steps: `Docs/FALLBACK_PLAN.md` (tag `pre-streamlit` → `4dc6f7c`).
- **`.dockerignore`** (approved): `.env`, `*.db`, `.venv/`, `__pycache__/`, `.git/`.

---

## Session log

- **2026-11-27/28:** Tasks 10–12 committed; policy 1.1; README expanded; deploy playbook written; everything pushed to `origin/master` (`d673178`). Next session: human creates the Render Blueprint and pastes the playbook step 4 outputs; then tick the Task 11 checklist, add the README screenshot, and optionally trim `ARCHITECTURE.md`.
- **2026-11-28:** Streamlit live demo built (`app/pipeline.py`, `streamlit_app.py`, scanner Semgrep fallback), merged into `master` with fallback tag `pre-streamlit`, pushed, and deployed on Streamlit Community Cloud; checked end to end on the live URL (`vulnerable.py` on payments → BLOCK, signal works). Render canceled. README, ARCHITECTURE, `Docs/FALLBACK_PLAN.md` and the playbook updated. AGENT.md §3/§4/§9 updated for Streamlit.
- **2026-11-28 (later):** Human condensed `ARCHITECTURE.md` (~2,300 words) and added `Docs/Mal_Architecture.pdf` and `Docs/Mal_Architecture_Diagrams.pdf`; committed and pushed (`37d6e1c`). README got a "Live demo" section with the URL and a try-it guide. Open for next session:
  - README screenshot.
  - README line "The design, threat model and roadmap are in ARCHITECTURE.md" is stale (those sections were removed).
  - ARCHITECTURE: "same JSON schema as the Part 1 triage" (line 94, D3) does not match the example fields; "prototype implements stages 1–5" overstates (no model ID recorded, no dependency scanning); "Mal" vs AGENT.md "MAL". Changes there need the PDFs re-exported by the human.
  - Delete the untracked `.playwright-mcp/` folder (browser test snapshots).
