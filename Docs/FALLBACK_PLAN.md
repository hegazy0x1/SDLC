# Fallback plan: Streamlit live-demo merge

What to do if the Streamlit merge causes a problem before or after deployment.

---

## 1. Current state (2026-11-28)

| Item | Value |
|---|---|
| Fallback tag | `pre-streamlit` → `4dc6f7c` (last `master` commit before the merge) |
| Feature branch | `streamlit-demo` (`1c7e0fe` code, `8815b90` docs) |
| Merge commit on `master` | `a0096a6` (`--no-ff`, so one revert undoes the whole feature) |
| Pushed? | **No.** `master` is 3 commits ahead of `origin/master` at the time of writing |

What the merge changed: `app/pipeline.py` (new), `streamlit_app.py` (new), `app/main.py`, `app/scanner.py`, `requirements.txt` (`streamlit==1.67.0`), `README.md`, `ARCHITECTURE.md`, `.gitignore` (`.streamlit/secrets.toml`).

Not changed: `app/policy.py` (`POLICY_VERSION` stays `"1.1"`), `app/models.py`, `app/llm.py`, `app/store.py`, `app/static/index.html`, `Dockerfile`, `render.yaml`, tests.

---

## 2. What was verified before the merge, and what was not

Verified locally on the merged `master`:

| Check | Result |
|---|---|
| `pytest -q` | 50 passed |
| Fresh venv from `requirements.txt` | installs, `pip check` clean |
| Scan with Semgrep **not** on `PATH` (fallback to the interpreter's folder) | `ok`, 8 findings on `samples/vulnerable.py` |
| `streamlit run streamlit_app.py` | starts, health `ok`, no errors in log |
| `uvicorn app.main:app`, `vulnerable.py` on `payments` | BLOCK, policy 1.1 |
| Streamlit UI with a real LLM, `vulnerable.py` on `payments` | BLOCK; simulated signal stored and component put under watch |

**Not verified:** the Docker build (Docker was not available), the Render deploy, the Streamlit Community Cloud deploy. The Docker image is larger because `requirements.txt` now includes Streamlit; the FastAPI app itself is unchanged.

---

## 3. Before pushing: quick checks

```bash
source .venv/bin/activate
git log --oneline -4                 # a0096a6 merge on top
pytest -q                            # expect 50 passed
docker build -t sdlc .               # on a machine with Docker
docker run -p 8000:8000 --env-file .env sdlc
curl -s localhost:8000/api/health    # {"status":"ok"}
```

Then push the branch and the tag, so the fallback point exists on GitHub too:

```bash
git push origin master
git push origin pre-streamlit
```

Render auto-deploys on every push to `master` (see `DEPLOY_PLAYBOOK.md`), and each deploy wipes `runs.db`.

---

## 4. Scenarios

### A. Problem found **before** pushing

Throw the merge away and go back to the tag:

```bash
git checkout master
git reset --hard pre-streamlit
```

This only rewrites local history, which is safe because nothing was pushed. It also discards uncommitted changes to tracked files (for example `CLAUDE.md`), so commit or stash them first. The work is still on the `streamlit-demo` branch.

### B. Problem found **after** pushing (Render app broken)

Undo the merge with a new commit. Do **not** reset or force-push a shared branch.

```bash
git checkout master
git revert -m 1 a0096a6        # -m 1 keeps master's side of the merge
pytest -q                      # expect the pre-merge suite to pass
git push origin master         # Render redeploys the pre-merge app
```

Then check `https://<service>.onrender.com/api/health` and rerun `DEPLOY_PLAYBOOK.md` step 4.

To bring the feature back later, revert the revert (`git revert <revert-commit>`); merging `streamlit-demo` again will not work, because Git considers it already merged.

### C. Only the Streamlit Community Cloud app has a problem

Leave `master` alone. The FastAPI/Render deploy does not use `streamlit_app.py`. Pause or delete the app in the Streamlit Community Cloud dashboard and use the Render URL for the demo.

### D. Semgrep does not run on Streamlit Community Cloud

The scanner fails closed: every run shows "Semgrep is not available" and is **BLOCK** (policy rule 1). The demo is safe but not useful. Use the Render deploy (scenario C). Do not change the scanner to report a missing Semgrep as "no findings".

### E. LLM keys missing or wrong on either host

Not a code problem. The app runs in fail-closed mode: prompt FLAG, triage unavailable, security reviewer required. Fix the three `LLM_*` values in the host's settings (Render: service → Environment; Streamlit: app → Secrets). Never put them in the repo.

### F. Render runs out of memory

Unrelated to Streamlit (the FastAPI app does not import it). Follow `DEPLOY_PLAYBOOK.md`: change `plan` to `1c-2g` in `render.yaml`.

---

## 5. Decision table

| Symptom | Scenario | Action |
|---|---|---|
| Tests fail or Docker build fails, not pushed | A | `git reset --hard pre-streamlit` |
| Render app down after push | B | `git revert -m 1 a0096a6`, push |
| Streamlit Cloud app errors, Render fine | C | Pause Streamlit app, keep `master` |
| Every Streamlit run is BLOCK with "Semgrep is not available" | D | Use Render for the demo |
| Prompt always FLAG, triage unavailable | E | Fix `LLM_*` settings on the host |
| Render out of memory | F | `plan: 1c-2g` |
