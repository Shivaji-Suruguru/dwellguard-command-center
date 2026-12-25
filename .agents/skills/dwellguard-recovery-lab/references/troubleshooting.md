# DwellGuard Recovery Lab — Troubleshooting Reference

Real issues hit while building and testing this extension of Project 5, with exact fixes. Always re-run `python3 tests/validate_project.py` after a fix.

## 1. `ModuleNotFoundError: No module named 'dwellguard_agent'` when running `eval/run_eval.py`

* **Symptom:** Running `python eval/run_eval.py --mode live` from the repo root fails on `from dwellguard_agent.agent import ...`.
* **Root cause:** When Python executes a script by path (`python eval/run_eval.py`), `sys.path[0]` is `eval/`, not the repo root, so the sibling package `dwellguard_agent/` is not importable.
* **Fix:** `eval/run_eval.py` already inserts the repo root at the top (`if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))`). If you copied the harness into another project, add the same two lines. Also run from the repo root with the virtualenv interpreter (`.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Linux/macOS).

## 2. `PermissionError: [WinError 32]` / database locked when regenerating the dataset

* **Symptom:** Running `python data/generate_dwellguard_data.py` on Windows fails with `WinError 32: The process cannot access the file because it is being used by another process` on `dwellguard_ops.db` (or `wh`/`policy`).
* **Root cause:** The MCP Toolbox server (and sometimes a running Streamlit session) keeps SQLite file handles open; on Windows open handles block unlink/replace.
* **Fix:** Stop MCP Toolbox first, then regenerate:
  ```powershell
  Get-Process toolbox -ErrorAction SilentlyContinue | Stop-Process -Force
  .\.venv\Scripts\python.exe data\generate_dwellguard_data.py --as-of 2026-12-25
  .\.venv\Scripts\python.exe toolbox\render_tools_yaml.py
  # restart Toolbox + Streamlit
  ```
  In Linux / Cloud Shell simply `Ctrl+C` the `02_run_local.sh` script, `rm -f data/dwellguard_*.db`, and rerun it.

## 3. `bash` on Windows fails with WSL `execvpe(/bin/bash) failed: No such file or directory`

* **Symptom:** Running `./infra/02_run_local.sh` or `bash -n entrypoint.sh` in PowerShell errors through `C:\Windows\system32\bash.exe` with a WSL relay error.
* **Root cause:** Windows' `bash.exe` is a WSL launcher stub with no Linux distribution installed; it is not a POSIX bash.
* **Fix:** Run the shell scripts in **Google Cloud Shell**, WSL2, Git Bash, or Linux/macOS. On Windows without WSL, use the PowerShell commands in `README.md` (`data/generate_dwellguard_data.py`, `toolbox/render_tools_yaml.py`, `toolbox.exe`, `python -m streamlit run app\command_center.py`). `tests/validate_project.py` probes for a real bash and automatically falls back to structural checks when only the WSL stub is present.

## 4. Gemini / ADK returns `404 NOT_FOUND` for the model

* **Symptom:** `404 NOT_FOUND. Publisher model .../models/gemini-2.5-flash was not found` (or similar) from the ADK Runner or the ungrounded side of `eval/run_eval.py`.
* **Root cause:** Model availability differs by project and location. In the reference project, `gemini-2.5-flash` and `gemini-2.5-pro` returned 404, while **`gemini-3.8-flash`** (and `gemini-3-flash-preview`) worked when `GOOGLE_CLOUD_LOCATION=global`.
* **Fix:**
  1. Set `GOOGLE_CLOUD_LOCATION="global"` in `.env` (keep `REGION="us-central1"` for Cloud Run).
  2. Set `GEMINI_MODEL="gemini-3.8-flash"` in `.env` and pass `--model gemini-3.8-flash` to `eval/run_eval.py`.
  3. Confirm `aiplatform.googleapis.com` is enabled and your user / runtime SA has `roles/aiplatform.user`.
  4. List models available to your project with `gcloud ai models list --region=global` or try `gemini-3-flash-preview`.

## 5. `403 PERMISSION_DENIED` / "API has not been used" / quota-project errors from REST or SDK

* **Symptom:** Direct `curl` or `google-genai` calls fail with a service-usage or quota-project error even though `gcloud` auth works.
* **Root cause:** ADC credentials need a quota project; the Generative Language / Gemini Enterprise Agent Platform REST endpoint expects `x-goog-user-project: <PROJECT_ID>` or a quota project in ADC.
* **Fix:** Run `gcloud auth application-default login` and ensure `.env` sets `GOOGLE_CLOUD_PROJECT` (and `PROJECT_ID`). For raw REST calls add header `x-goog-user-project: <PROJECT_ID>`.

## 6. `Duplicate tool name 'ops_get_recovery_kpis': the previously registered tool is shadowed`

* **Symptom:** ADK or Toolbox logs warn that `ops_get_recovery_kpis` is shadowed and cannot be called.
* **Root cause:** A read-only tool was listed in both the read toolset (`evidence_auditor_toolset`) **and** the action toolset (`recovery_ops_action_toolset`). The `recovery_ops_agent` loads both toolsets, so the second copy shadows the first.
* **Fix:** `recovery_ops_action_toolset` must contain **only** `ops_file_dispute`:
  ```yaml
  kind: toolset
  name: recovery_ops_action_toolset
  tools:
    - ops_file_dispute
  ```
  `tests/validate_project.py` enforces this invariant. After editing `tools.template.yaml`, re-render and restart Toolbox.

## 7. `POST /mcp/... => HTTP 200`, but `GET /api/version` returns `410 Gone`

* **Symptom:** Health-checking `http://127.0.0.1:5000/api/version` returns `{"status":"Gone","error":"/api native endpoints are disabled by default..."}`.
* **Root cause:** MCP Toolbox v1.19 disables legacy native REST endpoints; MCP is served at `/mcp/<toolset>` (JSON-RPC over HTTP).
* **Fix:** This is **not** an error. Check readiness with a TCP probe on port 5000 (the scripts do this) or use the `/mcp` endpoint via `toolbox-core`/`toolbox-adk`. Agent clients connect to `http://127.0.0.1:5000/mcp/<toolset>`.

## 8. `ops_file_dispute` returns `null` / no row, and KPIs do not move

* **Symptom:** The agent says the case could not be filed, the yellow warning banner appears, and no ledger row is added.
* **Root causes (all intentional):**
  * Case is already `FILED`, `RECOVERED`, or `EXPIRED` — not `AT_RISK`.
  * `evidence_status` is not `READY`.
  * The deadline is before `ops_meta.as_of_date` (snapshot `2026-12-25`).
  * The `case_id` does not exist (e.g., a hallucinated ID).
* **Why it is safe:** `trg_recovery_actions_guard` is a `BEFORE INSERT` trigger that rejects the insert, so there is no ledger row and no status change. `ops_file_dispute` returns zero rows.
* **Fix:** Ask the agent to list open cases (`ops_list_open_cases`) and file a real one. To reset the demo to the pristine snapshot (18 open cases, ledger 98 rows, `$106,107.05` secured), stop Toolbox and regenerate the dataset (see issue 2).

## 9. Warning: `App "dwellguard_command_center" can transfer between agents but has no context_cache_config`

* **Symptom:** ADK prints a long warning about transferring between agents without `context_cache_config`.
* **Root cause:** Informational performance hint: every `transfer_to_agent` swaps system instructions and tool declarations, so the prompt prefix changes and the full prompt is re-sent uncached.
* **Fix:** Safe to ignore for a local demo. To reduce latency/cost in production, configure implicit caching at the Gemini Enterprise Agent Platform level (`context_cache_config` on the ADK `App`). Do not add it blindly if your model/location does not support explicit caching.

## 10. Agent cannot see a Toolbox tool (e.g., asks for carrier terms but only calls policy search)

* **Symptom:** The specialist answers generically, says the data is unavailable, or claims it lacks a tool.
* **Root cause:** Either the tool is not in the toolset that agent consumes, or a read-only tool is missing `annotations.readOnlyHint: true`.
* **Fix:** Check the four toolsets in `toolbox/tools.template.yaml` against `build_agent_hierarchy()` in `dwellguard_agent/agent.py`. In this repo `policy_guardian_toolset` includes `wh_get_carrier_contract` because carrier-specific free days/rates live in the warehouse, while the policy docs define the general rules. Re-render `tools.yaml` and restart Toolbox after any change. Run `tests/validate_project.py` to confirm every tool is mapped to a toolset.

## 11. Streamlit shows "Waiting for MCP Toolbox connection at http://127.0.0.1:5000"

* **Symptom:** KPI cards render empty and a yellow warning names the connection error.
* **Root causes:** Toolbox isn't running; it started with an unrendered/missing `toolbox/tools.yaml`; a wrong `TOOLBOX_URL`; or the DB files are missing so rendering refuses.
* **Fix:**
  1. Check the process and port: `Get-Process toolbox` (Windows) / `ss -ltnp | grep 5000` (Linux).
  2. Read `toolbox/server.err.log` for the startup error.
  3. Confirm `data/dwellguard_*.db` exist; if not run `python data/generate_dwellguard_data.py --as-of 2026-12-25`.
  4. Confirm `toolbox/tools.yaml` was rendered: `python toolbox/render_tools_yaml.py`.
  5. Click **↻ Refresh** once Toolbox is up (the snapshot is cached in session state).

## 12. Cloud Run revision fails healthcheck or cold start times out

* **Symptom:** `gcloud run deploy` succeeds but the service URL returns 503/504, or the revision is not ready.
* **Fix:**
  ```bash
  gcloud run services logs read "${CLOUD_RUN_SERVICE:-dwellguard-command-center}" \
    --region="${REGION:-us-central1}" --project="${PROJECT_ID}" --limit=80
  ```
  Common causes:
  * Missing IAM for the runtime SA (`roles/aiplatform.user`) → Gemini calls fail at chat time; re-run `03_deploy_cloud_run.sh`.
  * The container is still booting Toolbox + Streamlit; cold starts take up to ~30s (the entrypoint waits up to 30s for loopback port 5000, Cloud Run timeout is 300s).
  * `.gcloudignore` accidentally excluded `data/` or `toolbox/`; the Docker build copies `data` and `toolbox`.
  * If you edited the Toolbox template, redeploy so the image bakes the new template.
* **Inspect the live service:** Cloud Logging captures both Streamlit and MCP Toolbox (loopback) logs.

## 13. Live evaluation fails or misses expected values

* **Symptom:** Grounded accuracy drops, or a question errors with a timeout.
* **Checks:**
  1. Toolbox must be running and the dataset **pristine** before running live eval: 18 open cases, 6 critical (`$11,159.45`), ledger 98 / `$106,107.05`. If you filed `RCO-2026-0090` in a demo, regenerate first (issue 2).
  2. `.env` / environment must have `PROJECT_ID` or `GOOGLE_CLOUD_PROJECT`, and ADC must be valid (`gcloud auth application-default login`).
  3. The first grounded run can be slow (multi-agent transfer + several tool turns); `--timeout 180` is the default per question.
  4. Each grounded question uses its own session, so conversation history does not leak between questions.
  5. Results: `eval/results/latest.json` and a timestamped copy. Failed rubric groups are recorded per question under `failed_groups` (0-based index into `required_groups`).

## 14. `python`/`python3` lacks packages or is the wrong version

* **Symptom:** `ModuleNotFoundError: No module named 'google.adk'` or `streamlit` when running scripts.
* **Root cause:** Global Python may be 3.10 without the project dependencies installed; this repo's dependencies live in `.venv`.
* **Fix:** Use the project virtualenv: `.venv\Scripts\python.exe` on Windows, `.venv/bin/python` on Linux/macOS. Recreate it with `python -m venv .venv && pip install -r requirements.txt` if needed. `data/generate_dwellguard_data.py` and `tests/validate_project.py` are stdlib-only and work with any Python 3.11+.
