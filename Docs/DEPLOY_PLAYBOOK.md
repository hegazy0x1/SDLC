# Deploy playbook: MAL Secure SDLC on Render

> **Not in use.** The Render deployment was canceled on 2026-11-28. The live demo runs on Streamlit Community Cloud (https://hegazysdlc.streamlit.app/, see the README). This playbook is kept for reference in case the FastAPI app is deployed on Render later.

Status: **dev mode** on the free plan. If it goes well, move to a paid plan (section 7).

Source: Render docs (blueprint spec, Docker, web services, free tier, compute plans, disks, deploys, environment variables, health checks), read 2026-11-27. The pricing page returned 404, so prices are not included.

---

## 0. Facts from the Render docs that affect us

| Topic | What Render does | Impact on us |
|---|---|---|
| Plan | `free` = 0.1 CPU / 512 MB. With no `plan:`, Render defaults to `0.5c-512mb` (paid). Smallest plan with ≥ 1 GB: `1c-2g` (1 CPU / 2 GB) | `render.yaml` sets `plan: free` explicitly |
| PORT | Render sets `PORT=10000` and expects a bind on `0.0.0.0` | The Dockerfile `CMD` already uses `${PORT:-8000}`; no change |
| `sync: false` env vars | Values are prompted **only when the service is first created**; later Blueprint syncs ignore them | Have the 3 values ready before clicking Deploy. Change them later on the service's Environment page |
| Filesystem | Ephemeral, wiped on every deploy. Persistent disks are paid-only | `runs.db` resets on every deploy (documented in the README) |
| Free spin-down | After 15 min without traffic; cold start about 1 min. 750 free instance hours per workspace per month. Render may restart free services at any time | A restart also clears the in-memory watch list, so run the feedback-loop demo in one sitting |
| Docker | `.dockerignore` is honored. Env vars are passed to the build as build args | The Dockerfile has no `ARG`, so the API key never enters the image |
| Health check | `healthCheckPath` is valid for web services; without it Render uses a TCP check | `render.yaml` uses `/api/health` |
| Region | `oregon` (default), `ohio`, `virginia`, `frankfurt`, `singapore`. **Cannot be changed after creation** | `render.yaml` uses `frankfurt` |
| Auto-deploy | On by default: every push to the branch redeploys (`autoDeployTrigger`: `commit` / `checksPass` / `off`) | Each push wipes run history. Set `autoDeployTrigger: off` to control this during a demo |
| Shell | No shell or SSH on the free plan | The in-container SQLite version can't be printed on free; the signal POST in step 4 is the functional proof |

Current `render.yaml`:

```yaml
services:
  - type: web
    name: mal-secure-sdlc
    runtime: docker
    plan: free
    region: frankfurt
    dockerfilePath: ./Dockerfile
    healthCheckPath: /api/health
    envVars:
      - key: LLM_BASE_URL
        sync: false
      - key: LLM_API_KEY
        sync: false
      - key: LLM_MODEL
        sync: false
```

---

## 1. Pre-flight (local)

1. `source .venv/bin/activate && pytest -q` must pass.
2. Commit, then push: `git push origin master`. Render reads `render.yaml` from GitHub.
3. Have the three values ready: `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`.

## 2. Create the Blueprint (Render dashboard)

1. **New → Blueprint**.
2. Connect GitHub if prompted, then click **Connect** next to `hegazy0x1/SDLC`.
3. Blueprint name: any. Branch: `master`. Leave Blueprint Path as the default (`render.yaml` is at the repo root).
4. Enter the 3 env var values when prompted. This is the only time you are asked.
5. Review the planned changes (1 web service, plan `free`, region `frankfurt`), then click **Deploy Blueprint**.

## 3. Watch the build

- Open the service and go to **Deploys** to follow build and deploy progress. Expect `pip install` (Semgrep is large), then `uvicorn` starting.
- If it fails or keeps restarting, check the log for an out-of-memory error. On `free` (512 MB), that is the main risk. Fix: section 7.
- To retry: **Deploys → Manual Deploy → Deploy latest commit**, or **Clear build cache & deploy**.

## 4. Verify on the live URL

Run these from the repo root on your machine, replacing the URL:

```bash
URL=https://<your-service>.onrender.com

# 1. Health
curl -s $URL/api/health                      # expect {"status":"ok"}

# 2. One BLOCK run with the vulnerable sample (proves Semgrep runs in the container)
RUN=$(curl -s -X POST $URL/api/runs \
  --form-string "prompt=Add a transfer endpoint" \
  --form-string "component=payments" \
  -F "file=@samples/vulnerable.py" \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print(r['id']); print(r['scan']['status'], r['decision']['decision'], file=sys.stderr)")
# stderr should show: ok BLOCK

# 3. Signal: proves json_insert works on the container's SQLite
curl -s -X POST $URL/api/runs/$RUN/signal \
  -H "Content-Type: application/json" -d '{"type":"auth_failure_spike"}' \
  | python3 -c "import sys,json; r=json.load(sys.stdin); print(len(r['signals']), r['signals'][0]['simulated'])"
# expect: 1 True
```

If step 3 prints `1 True`, the container's SQLite supports the `json_insert` call that `store.append_signal` uses. A 500 there means the SQLite build is too old.

## 5. Demo pass in the browser

- The banner "Demo only — do not paste real customer data or real secrets." and the label "Simulated AI-generated code" are visible.
- Run at least 3 README scenarios:
  - `samples/vulnerable.py` → BLOCK + remediation brief.
  - `samples/clean.py` + component `financing` → PASS + component owner + Sharia compliance reviewer.
  - Feedback loop: simulate a signal on a `payments` run, then re-run on `payments` → security reviewer required. Do this without a long pause; a restart clears the watch list.
- Take the screenshot for the README placeholder.

## 6. After a successful deploy

- Tick the Task 11 checklist in `AGENT_TASKS.md` and update the progress table in `CLAUDE.md`.
- Remember: each push redeploys and resets run history.

---

## 7. Moving to a paid plan (after dev mode)

1. **Plan.** In `render.yaml`, change `plan: free` to `plan: 1c-2g` (1 CPU / 2 GB, the smallest plan with ≥ 1 GB for Semgrep). Commit and push; the Blueprint sync applies it. Paid services don't spin down.
2. **Shell access.** Paid plans have a shell. Use it to run the check the free plan can't:
   `python -c "import sqlite3; print(sqlite3.sqlite_version)"`
3. **Persistent run history (optional, needs a code change).** Paid plans can attach a disk:
   ```yaml
       disk:
         name: runs-data
         mountPath: /app/data
         sizeGB: 1
   ```
   - `store.DB_PATH` is currently the relative path `runs.db` (inside `/app`), so the app would need to write to `/app/data/runs.db` instead. That is a code change; get approval first.
   - Do **not** mount the disk at `/app`; it would hide the application code.
   - A disk disables zero-downtime deploys and prevents scaling beyond one instance.
   - The watch list stays in memory and still resets on restart.
4. **Re-verify.** Repeat sections 3–5 after the switch.
