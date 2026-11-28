# Fallback plan: Streamlit live-demo merge

What to do if the Streamlit merge or the live demo causes a problem.

The live demo runs on Streamlit Community Cloud: https://hegazysdlc.streamlit.app/. The planned Render deployment was canceled on 2026-11-28; `Dockerfile` and `render.yaml` stay in the repo as an optional path (`DEPLOY_PLAYBOOK.md`).

---

## 1. Current state (2026-11-28)

| Item | Value |
|---|---|
| Fallback tag | `pre-streamlit` → `4dc6f7c` (last `master` commit before the merge), pushed to GitHub |
| Feature branch | `streamlit-demo` (`1c7e0fe` code, `8815b90` docs) |
| Merge commit on `master` | `a0096a6` (`--no-ff`, so one revert undoes the whole feature) |
| Pushed? | Yes. `master` and the tag are on `origin` |
| Live deploy | Streamlit Community Cloud, main file `streamlit_app.py`, `LLM_*` values in the app's Secrets settings |

What the merge changed: `app/pipeline.py` (new), `streamlit_app.py` (new), `app/main.py`, `app/scanner.py`, `requirements.txt` (`streamlit==1.67.0`), `README.md`, `ARCHITECTURE.md`, `.gitignore` (`.streamlit/secrets.toml`).

Not changed: `app/policy.py` (`POLICY_VERSION` stays `"1.1"`), `app/models.py`, `app/llm.py`, `app/store.py`, `app/static/index.html`, `Dockerfile`, `render.yaml`, tests.

---

## 2. What was verified, and what was not

| Check | Result |
|---|---|
| `pytest -q` on the merged `master` | 50 passed |
| Fresh venv from `requirements.txt` | installs, `pip check` clean |
| Scan with Semgrep **not** on `PATH` (fallback to the interpreter's folder) | `ok`, 8 findings on `samples/vulnerable.py` |
| Local `streamlit run` and `uvicorn`, `vulnerable.py` on `payments` | BLOCK, policy 1.1 |
| **Live app**, `vulnerable.py` on `payments` | Intake ALLOW, 8 findings, triage available, **BLOCK**, policy 1.1, remediation brief shown |
| **Live app**, simulated signal | stored; `payments` put under watch |

**Not verified:** the Docker build (Docker was not available). It is not used by the live demo.

---

## 3. Before pushing a change

Every push to `master` redeploys the live demo, and a restart clears its run history and watch list.

```bash
source .venv/bin/activate
pytest -q                            # expect 50 passed
streamlit run streamlit_app.py       # quick manual run on http://localhost:8501
git push origin master
```

After the redeploy, open the live app and run `samples/vulnerable.py` on `payments`: expect BLOCK with 8 findings.

---

## 4. Scenarios

### A. A change breaks the live demo

Undo the merge with a new commit. Do **not** reset or force-push `master`.

```bash
git checkout master
git revert -m 1 a0096a6        # -m 1 keeps master's side of the merge
pytest -q
git push origin master
```

This removes `streamlit_app.py`, so the Streamlit app will no longer start. Use it only when the shared code (`app/pipeline.py`, `app/main.py`, `app/scanner.py`) is the problem and the FastAPI app must be restored; otherwise prefer B.

To bring the feature back later, revert the revert (`git revert <revert-commit>`); merging `streamlit-demo` again will not work, because Git considers it already merged.

### B. A later commit breaks the live demo

Revert just that commit and push; the app redeploys:

```bash
git revert <bad-commit>
pytest -q
git push origin master
```

### C. The live app is down or stuck

In the Streamlit Community Cloud dashboard, open the app's **⋮** menu and choose **Reboot app**. If it still fails, check the app's logs there. As a last resort, run the demo locally (`streamlit run streamlit_app.py`, or `uvicorn app.main:app` for the FastAPI dashboard).

### D. Semgrep stops running on Streamlit Community Cloud

It ran on 2026-11-28. If it stops, the scanner fails closed: every run shows "Semgrep is not available" and is **BLOCK** (policy rule 1). The demo is safe but not useful; run it locally (scenario C). Do not change the scanner to report a missing Semgrep as "no findings".

### E. LLM keys missing, wrong or revoked

Not a code problem. The app runs in fail-closed mode: prompt FLAG, triage unavailable, security reviewer required. Fix the three `LLM_*` values in the app's **⋮ → Settings → Secrets** (top-level TOML keys) and reboot if needed. Never put them in the repo. Rotate any key that was pasted into a chat or a file.

### F. Stale state before a demo

A previous test may leave components under watch, which adds a security reviewer to new runs. Reboot the app (scenario C) to clear the watch list and run history.

---

## 5. Decision table

| Symptom | Scenario | Action |
|---|---|---|
| Shared pipeline code broken after the merge | A | `git revert -m 1 a0096a6`, push |
| A later commit broke the live app | B | `git revert <bad-commit>`, push |
| Live app down or stuck | C | Reboot app; else run locally |
| Every run is BLOCK with "Semgrep is not available" | D | Run locally |
| Prompt always FLAG, triage unavailable | E | Fix `LLM_*` in Secrets |
| Unexpected "under watch" reviewer before a demo | F | Reboot app |
