# DwellGuard Command Center — Implementation Guide

A step-by-step runbook to reproduce, test, evaluate, and deploy the **DwellGuard Command Center** — a Skill Ville challenge submission that extends Project 5 (ADK + MCP Toolbox Multi-Agent App) to ocean-freight Demurrage & Detention recovery.

> **Stack:** Google ADK · MCP Toolbox for Databases v1.19.0 · Gemini Enterprise Agent Platform (`gemini-3.8-flash`) · Streamlit + Plotly · local-first SQLite + FTS5 · Cloud Run
>
> **Paired docs:** [`README.md`](../README.md) · [`docs/BLOG_POST.md`](BLOG_POST.md) · guided skill [`.agents/skills/dwellguard-recovery-lab/SKILL.md`](../.agents/skills/dwellguard-recovery-lab/SKILL.md) · standalone skill [`skills/byod-leakage-recovery-agent/SKILL.md`](../skills/byod-leakage-recovery-agent/SKILL.md)

---

## 0. What You Will Have at the End

| Artifact | Where |
|---|---|
| Deterministic synthetic D&D dataset (1,434 invoices, 4 carriers, 175 cases, 10 policies) | `data/` (SQLite + CSVs + facts JSON) |
| MCP Toolbox config: 4 SQLite sources, 13 tools (12 read-only + 1 gated write), 4 toolsets | `toolbox/tools.template.yaml` |
| 4-agent Google ADK hierarchy | `dwellguard_agent/agent.py`, `runtime.py` |
| Google-colored command center UI | `app/command_center.py` |
| Grounded vs. ungrounded evaluation harness + golden set | `eval/` |
| Zero-dependency validator | `tests/validate_project.py` |
| Cloud Run deployment scripts | `infra/` + `Dockerfile` + `entrypoint.sh` |
| Diagrams, blog, guide, skills, OKF context bundle | `docs/`, `skills/`, `.agents/`, `okf_bundle/` |

**Prerequisites**

- Python 3.11+ (tested on 3.12) and a virtualenv
- `gcloud` CLI with an authenticated account, an active billing project, and Application Default Credentials (`gcloud auth application-default login`)
- Ability to enable APIs and use `aiplatform.googleapis.com` in that project
- No external database provisioning is needed (that is the point of the SQLite local-first design)

**Cost & credits:** Local development costs nothing beyond your Gemini API usage (the live eval runs 10 grounded multi-agent questions + 10 short ungrounded calls). Cloud Run deployment is optional and requires a billing-enabled project; the demo is synthetic, so keep the cleanup step in mind. Skill Ville no-cost credits: https://g.dev/credits/skill-ville.

---

## 1. Configure the Environment

```bash
cp .env.example .env
```

Edit `.env`:

```bash
export PROJECT_ID="your-gcp-project-id"
export REGION="us-central1"
export GOOGLE_GENAI_USE_VERTEXAI="TRUE"        # SDK env var kept for backward compatibility
export GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
export GOOGLE_CLOUD_LOCATION="global"
export GEMINI_MODEL="gemini-3.8-flash"
export TOOLBOX_URL="http://127.0.0.1:5000"
export TOOLBOX_VERSION="1.19.0"
export DWELLGUARD_DATA_DIR="data"
export CLOUD_RUN_SERVICE="dwellguard-command-center"
export CLOUD_RUN_SA_NAME="dwellguard-cmd-sa"
```

> **Why the `VERTEXAI` variable name?** The underlying `google-genai` SDK reads `GOOGLE_GENAI_USE_VERTEXAI` to select the Gemini Enterprise Agent Platform backend. The product name used everywhere in docs and UI is **Gemini Enterprise Agent Platform**.

Create the virtualenv and install dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

`requirements.txt` pins minimums only: `google-adk`, `toolbox-adk`, `toolbox-core`, `streamlit`, `plotly`, `pandas`, `PyYAML`, `httpx` (plus Pillow, pulled in by Streamlit, for `docs/render_diagrams.py`).

**Verify live Gemini access before debugging anything else:**

```python
import os
from google import genai
from google.genai import types
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
os.environ["GOOGLE_CLOUD_PROJECT"] = os.environ["PROJECT_ID"]
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
client = genai.Client()
r = client.models.generate_content(
    model=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"),
    contents="Reply with the single word: pong",
    config=types.GenerateContentConfig(temperature=0.0),
)
print(r.text)
```

During development for this repo, `gemini-2.5-flash` and `gemini-2.5-pro` returned `404 NOT_FOUND` in the target project, while **`gemini-3.8-flash`** worked in `global`. If your project differs, list available models and set `GEMINI_MODEL` accordingly. If you call REST directly, include `x-goog-user-project: <PROJECT_ID>`.

---

## 2. Enable APIs & Least-Privilege User IAM

```bash
./infra/01_enable_apis_and_iam.sh
```

What it does:

- Enables `run.googleapis.com`, `cloudbuild.googleapis.com`, `artifactregistry.googleapis.com`, `aiplatform.googleapis.com`.
- If `PRINCIPAL_EMAIL` is set in `.env`, binds `roles/aiplatform.user`, `roles/serviceusage.serviceUsageConsumer`, and `roles/run.developer` to that user, each with `--condition=None` (required by current `gcloud`).

Optional first validation (offline, zero cloud spend):

```bash
python3 tests/validate_project.py
python3 eval/run_eval.py --mode offline
```

Expected tail of the validator: `ALL DWELLGUARD COMMAND CENTER VALIDATION CHECKS PASSED!`. On a host without a real POSIX bash, the shell check prints a note that structural checks were used instead of `bash -n`.

---

## 3. Understand & Regenerate the Dataset

```bash
python3 data/generate_dwellguard_data.py --as-of 2026-12-25
```

The generator is deterministic (fixed RNG seed) and writes:

| File | Contents |
|---|---|
| `data/dwellguard_wh.db` (generated, gitignored) | `invoices` (1,434), `containers` (1,400), `carrier_contracts` (4), `carriers` (4) |
| `data/dwellguard_ops.db` (generated, gitignored) | `recovery_cases` (175), `recovery_actions` (98-row ledger), `ops_meta` (4 keys), triggers `trg_recovery_actions_guard` & `trg_recovery_actions_apply` |
| `data/dwellguard_policy.db` (generated, gitignored) | `policy_docs` (10), `policy_chunks` (30), FTS5 virtual table `policy_search_idx` |
| `data/csv/*.csv` (generated, gitignored) | Exports of all 6 business tables |
| `data/dataset_summary.json` & `data/eval_facts.json` (committed) | Authoritative snapshot facts for the UI, eval, validator and docs |

> **Fresh clone / clean image:** the generator runs automatically — `02_run_local.sh`, `Dockerfile` (`RUN python3 /app/data/generate_dwellguard_data.py --as-of 2026-12-25`), and `tests/validate_project.py` all rebuild the same deterministic snapshot when the DBs are missing. On Windows, stop MCP Toolbox before regenerating locally (`WinError 32`).

**How the synthetic world is constructed (schema-first, see `data/generate_dwellguard_data.py`):**

- **Carriers & contracts** (all fictional): Oceanic Line (`CAR-OCNL`, 4 free demurrage / 5 free detention, $185 / $145, 60-day dispute window, `holiday_excluded=1`), Pacifica Container Line (`CAR-PCL`, 5/7, $210/$165, 90 days, `holiday_excluded=0`), Nordsee Lines (`CAR-NORD`, 3/4, $195/$150, 45 days, `holiday_excluded=0`), Atlas Maritime (`CAR-ATLS`, 4/6, $175/$135, 75 days, `holiday_excluded=1`). Rate caps are set per contract and flagged by `RATE_CAP_BREACH` when exceeded.
- **Containers** have a full event timeline: discharge, availability, gate-out, empty return, port-closure days, weekend/holiday days inside the window, customs-hold days, region (APAC / Europe / North America), port, and business unit.
- **Invoices** are audited against the contract: `billed_amount_usd`, `compliant_amount_usd`, `overcharge_usd = billed - compliant`, one of seven root-cause `issue_type`s (or `CLEAN`), a `basis_code`, and the governing `policy_ref`:
  - `FREE_TIME_NOT_APPLIED` → `DMG-RULE-04`
  - `DETENTION_STARTS_EARLY` → `DMG-RULE-05`
  - `HOLIDAY_WEEKEND_COUNTED` → `DMG-RULE-07` (only on contracts with `holiday_excluded=1`)
  - `DUPLICATE_CHARGE` → `DMG-RULE-11`
  - `RATE_CAP_BREACH` → `DMG-RULE-15`
  - `WAIVER_NOT_NETTED` → `DMG-RULE-18`
  - `PORT_CLOSURE_WAIVER` → `DMG-WAIVER-02`
- **Recovery cases** open only for invoice lines with `overcharge_usd >= 400` (the `DMG-POL-2026-01` threshold). Each case gets a deadline = invoice date + contract dispute window, evidence status (`READY` for all open cases), a state (`AT_RISK`, `FILED`, `RECOVERED`, or `EXPIRED`), an evidence pack reference, and an internal `recommended_action` code that the UI/agents translate to plain English.
- **Historical ledger**: each `FILED` or `RECOVERED` case corresponds to one immutable row in `recovery_actions`; seeded cases sum to **$106,107.05** across 98 rows. `ops_meta.as_of_date = 2026-12-25` drives all day-count math.

### Verify facts with SQL (read-only, safe while Toolbox runs)

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path
ops = sqlite3.connect(f"{Path('data/dwellguard_ops.db').resolve().as_uri()}?mode=ro", uri=True)
wh  = sqlite3.connect(f"{Path('data/dwellguard_wh.db').resolve().as_uri()}?mode=ro", uri=True)
pol = sqlite3.connect(f"{Path('data/dwellguard_policy.db').resolve().as_uri()}?mode=ro", uri=True)
print(wh.execute("SELECT COUNT(*), ROUND(SUM(billed_amount_usd),2), ROUND(SUM(overcharge_usd),2) FROM invoices").fetchone())
print(ops.execute("SELECT case_status, COUNT(*), ROUND(SUM(expected_recovery_usd),2) FROM recovery_cases GROUP BY case_status").fetchall())
print(ops.execute("SELECT COUNT(*), ROUND(SUM(recovery_amount_usd),2) FROM recovery_actions").fetchone())
print(ops.execute("SELECT case_id, deadline_date, expected_recovery_usd, issue_type, policy_ref FROM recovery_cases WHERE case_status='AT_RISK' ORDER BY deadline_date, case_id LIMIT 3").fetchall())
print(pol.execute("SELECT policy_ref FROM policy_search_idx WHERE policy_search_idx MATCH 'holiday exclusion' ORDER BY rank LIMIT 3").fetchall())
PY
```

Expected snapshot: `(1434, 2396380.53, 209090.53)` · `AT_RISK 18 / $27,139.45`, `EXPIRED 59 / $57,358.62`, `FILED 33 / $27,999.08`, `RECOVERED 65 / $78,107.97` · ledger `(98, 106107.05)` · first open cases start with `RCO-2026-0090` (2026-12-26, $1,155.00, `FREE_TIME_NOT_APPLIED`, `DMG-RULE-04`).

---

## 4. MCP Toolbox Configuration (Schema-First)

Open `toolbox/tools.template.yaml` before changing anything. Structure:

- **Sources (4):** `policy-source`, `warehouse-source`, `ops-readonly-source`, `ops-action-source` — all `type: sqlite`, pointing at the three DBs via `{{DATA_DIR}}`. Privilege separation is expressed at the source level even though `ops-readonly-source` and `ops-action-source` share `dwellguard_ops.db`.
- **Tools (13):**

| Tool | Source | Kind | Parameters | Returns |
|---|---|---|---|---|
| `policy_search` | `policy-source` | read | `query` | ranked FTS5 matches with `policy_ref`, section, highlighted snippet |
| `policy_lookup` | `policy-source` | read | `policy_ref` | full ordered sections of one policy |
| `wh_get_leakage_by_region` | `warehouse-source` | read | — | invoices, billed, leaked, recoverable, error-rate % by region |
| `wh_get_carrier_scorecard` | `warehouse-source` | read | — | carrier-level invoices, billed, leaked, leakage rate, error rate |
| `wh_get_issue_breakdown` | `warehouse-source` | read | — | root cause, `policy_ref`, lines, leaked USD, avg overcharge |
| `wh_get_carrier_contract` | `warehouse-source` | read | `carrier_ref` | free days, rates, caps, window, `holiday_excluded` |
| `wh_get_invoice_audit` | `warehouse-source` | read | `invoice_id` | full audit trail + container timeline |
| `ops_get_recovery_kpis` | `ops-readonly-source` | read | — | open cases, recoverable now, critical ≤7d, ledger count/sum, recovered/expired, as-of |
| `ops_list_open_cases` | `ops-readonly-source` | read | `region` | open cases ordered by deadline then case_id, with days left, priority, action |
| `ops_get_case_details` | `ops-readonly-source` | read | `case_id` | everything about one case incl. evidence pack and timestamps |
| `ops_build_evidence_pack` | `ops-readonly-source` | read | `case_id` | evidence pack ref, summary, `eligible_to_file` (1/0), status |
| `ops_get_recovery_ledger` | `ops-readonly-source` | read | — | latest 25 immutable ledger rows |
| `ops_file_dispute` | `ops-action-source` | **write** | `case_id`, `actor_id` | `INSERT … SELECT … WHERE AT_RISK + READY … RETURNING …` |

- **Annotations:** every read tool has `readOnlyHint: true` and `idempotentHint: true`; only `ops_file_dispute` has `readOnlyHint: false`.
- **Toolsets (4):** `policy_guardian_toolset` (`policy_search`, `policy_lookup`, `wh_get_carrier_contract`), `leakage_analyst_toolset` (5 warehouse tools), `evidence_auditor_toolset` (5 ops read tools), `recovery_ops_action_toolset` (**only** `ops_file_dispute`).

> **Lesson learned:** in the first live run, `policy_guardian_toolset` did not include `wh_get_carrier_contract`, so the policy agent answered generic free-time rules and honestly said it couldn't see Pacifica's exact days (29 fruitless policy searches, 163 seconds, FAIL). Adding the shared read-only contract tool to the policy toolset fixed it. Rule: if an agent's instructions mention a tool, that tool must be in its toolset — and `tests/validate_project.py` + a live eval catch mismatches.

Render and start Toolbox:

```bash
python3 toolbox/render_tools_yaml.py
./toolbox/toolbox --config toolbox/tools.yaml --address 127.0.0.1 --port 5000 --disable-reload \
  --allowed-origins http://localhost:8080,http://127.0.0.1:8080 --allowed-hosts localhost,127.0.0.1
```

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\python.exe toolbox\render_tools_yaml.py
Start-Process -FilePath ".\toolbox\toolbox.exe" -ArgumentList "--config","toolbox/tools.yaml","--address","127.0.0.1","--port","5000","--disable-reload","--allowed-origins","http://localhost:8501,http://127.0.0.1:8501","--allowed-hosts","localhost,127.0.0.1" -RedirectStandardOutput "toolbox\server.out.log" -RedirectStandardError "toolbox\server.err.log" -WindowStyle Hidden
```

Expected startup log: `Initialized 4 sources`, `Initialized 13 tools`, `Initialized 5 groups` (the 4 toolsets + `default`), `Server ready to serve!`. `/api/version` returning HTTP 410 is normal in v1.19 (native endpoints disabled); MCP is served at `/mcp/<toolset>`.

**Verify tools directly with `toolbox-core`:**

```python
from toolbox_core import ToolboxSyncClient
with ToolboxSyncClient("http://127.0.0.1:5000") as c:
    print(c.load_tool("ops_get_recovery_kpis")())
    print(c.load_tool("wh_get_carrier_contract")(carrier_ref="Pacifica"))
    print(c.load_tool("ops_file_dispute")(case_id="RCO-2026-0090", actor_id="adk-gemini-copilot"))
    print(c.load_tool("ops_file_dispute")(case_id="RCO-2026-0090", actor_id="adk-gemini-copilot"))  # null, no side effect
```

The first `ops_file_dispute` call returns the new ledger row (`recovery_amount_usd = 1155.0`, `action_type = FILE_DISPUTE`) and moves the case to `FILED`; the second call returns `null`. **Reset afterwards** (stop Toolbox → regenerate → restart) so the demo and eval start from the pristine snapshot.

---

## 5. Run the Command Center Locally

**Linux / macOS / Cloud Shell (one command):**

```bash
./infra/02_run_local.sh
```

It generates the dataset if missing, downloads MCP Toolbox v1.19.0 for your OS/arch if absent, renders `tools.yaml`, starts Toolbox on `127.0.0.1:5000`, waits for the TCP port, and launches Streamlit on port 8080 (Cloud Shell: **Web Preview → port 8080**).

**Windows (two terminals):** run Toolbox as shown above, then:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app\command_center.py --server.port 8501 --server.headless=true
```

### UI tour

1. **Top strip:** Google 4-color bar, "DwellGuard Command Center" title, **↻ Refresh** button, and the slim **Control Plane** ribbon (5 chips light up as tools are used: Policy Context, Leakage Warehouse, Recovery Ops Live, Gated Action, ADK Multi-Agent).
2. **KPI cards (4):** Open At-Risk Cases (`18 cases`, `$27,139.45 recoverable now · as of 2026-12-25`); Leakage Found in Audit Scope (`$209.1K`, `8.7% of $2.40M billed · 1,434 invoices audited`); Deadline Watch ≤ 7 days (`6 cases`, `$11,159.45 expiring soon`); Recovery Secured (`$106.1K`, `98 disputes filed · 65 recovered to date`). Each card carries a source pill naming the layer behind it.
3. **Left pane tabs:**
   - **Live Recovery Queue:** region filter, horizontal stacked bar of recoverable USD by region & priority, 18-row table (Case, Carrier, Region, Root Cause, Days Left with 🔴/🟠/🟢, Expected Recovery, Evidence, Next Step).
   - **Leakage by Region & Carrier:** regional leakage bar chart, carrier scorecard table, root-cause table with policy refs.
   - **Filed Disputes Ledger:** latest 25 ledger rows (immutable audit trail).
4. **Right pane — copilot:** 4 one-click starter prompts (their labels are dynamic: the fourth uses the first open case ID returned by `ops_list_open_cases`, which is `RCO-2026-0090` thanks to `ORDER BY deadline_date, case_id`), chat history with agent badges and a "Behind the scenes · N live data check(s)" expander listing every tool call tagged **Read-only** or **Verified Action**.

### Headless UI smoke test (no browser needed)

```bash
PYTHONIOENCODING=utf-8 .venv/bin/python - <<'PY'
import re, sys
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app/command_center.py", default_timeout=120).run()
assert not at.exception, at.exception
print([t.label for t in at.tabs])
print([b.label for b in at.button][:5])
cards = [m.value for m in at.markdown if "kpi-val" in m.value and "kpi-label" in m.value]
for m in cards:
    print(re.search(r'kpi-label">([^<]+)', m).group(1), "→", re.search(r'kpi-val">([^<]+)', m).group(1))
PY
```

Expected: 3 tabs, buttons `['↻ Refresh', '📘 What are our free-time rules?', '🔎 Where is leakage concentrated?', '⏰ Which cases need action now?', '⚡ File dispute for RCO-2026-0090']`, 4 KPI cards with values `18 cases`, `$209.1K`, `6 cases`, `$106.1K`, and zero exceptions.

---

## 6. The Multi-Agent Team & Closed-Loop Demo

`dwellguard_agent/agent.py` builds the hierarchy (all `gemini-3.8-flash`):

- `dwellguard_command_agent` (orchestrator) → transfers to one of:
  - `policy_guardian_agent` — toolset `policy_guardian_toolset`; cites policies, translates codes, no write tools.
  - `leakage_analyst_agent` — toolset `leakage_analyst_toolset`; leads with the biggest finding, always cites `policy_ref`, no write tools.
  - `recovery_ops_agent` — toolsets `evidence_auditor_toolset` + `recovery_ops_action_toolset`; strict safety block: file only on explicit case ID, inspect first, re-read KPIs/ledger after filing, report `null` as failure.

`dwellguard_agent/runtime.py` provides:

- `AsyncAgentBridge` — a persistent background asyncio loop running ADK's `Runner` with `InMemorySessionService`; each chat collects `agents_invoked`, tool calls (marking `ops_file_dispute` as a write action), layers activated (`TOOL_TO_LAYERS`), and the final reply text.
- `fetch_dashboard_snapshot()` — synchronous read-only `ToolboxSyncClient` calls that load KPIs, open cases, latest ledger, region leakage, carrier scorecard, and issue breakdown for the dashboard cards and tabs.

### Guided prompts

| Prompt | Expected behavior |
|---|---|
| "What are our contract free-time rules for demurrage and detention, and which carriers exclude weekends and holidays? Cite the policy references." | `policy_guardian_agent` → `policy_search`/`policy_lookup`/`wh_get_carrier_contract`; cites `DMG-RULE-04`, `DMG-RULE-07`; Pacifica 5/7 calendar days; Oceanic 4/5 and Atlas 4/6 exclude weekends & holidays |
| "Where is our D&D leakage concentrated by region, carrier, and root cause? Summarize the top findings with dollars and the policy references." | `leakage_analyst_agent` → APAC `$90,874.37`; Pacifica `$63,176.65`; duplicate charge `$71,895.00` (34 lines, `DMG-RULE-11`) |
| "Which open recovery cases need action in the next 7 days? List them with deadlines, amounts, and what evidence we need." | `recovery_ops_agent` → 6 critical cases `$11,159.45`; `RCO-2026-0090` 1 day left, `$1,155.00`, evidence pack details |
| "File a dispute for case RCO-2026-0090 now using our gated action and report the updated recovery KPIs." | Details/evidence check → `ops_file_dispute` → `ops_get_recovery_kpis` + `ops_get_recovery_ledger`; open 18→17, recoverable `$27,139.45`→`$25,984.45`, filed 98→99, secured `$106,107.05`→`$107,262.05`; green banner + refreshed queue/ledger |

**Negative tests (must hold):**

1. *"File a dispute"* with no case ID → agent lists open cases and asks which one; **no** `ops_file_dispute` call is made.
2. Asking again for `RCO-2026-0090` → `ops_file_dispute` returns `null`; yellow warning banner; no ledger row added, KPIs unchanged.
3. Asking to file a nonexistent/closed/expired case → same null/no side effect behavior.

---

## 7. Evaluation Harness: Grounded vs. Ungrounded

```bash
python3 eval/run_eval.py --mode offline                 # rubric + golden set sanity, no network
python3 eval/run_eval.py --mode live --model gemini-3.8-flash   # needs Toolbox + ADC + pristine snapshot
```

`eval/golden_questions.jsonl` has 10 questions across 10 topics, each graded by keyword/regex groups (all groups must match):

| ID | Topic | Ground truth tested |
|---|---|---|
| Q01 | contract_terms | Pacifica: 5 free demurrage, 7 free detention, weekends/holidays **not** excluded |
| Q02 | regional_leakage | APAC `$90,874.37` highest leakage |
| Q03 | root_cause | Duplicate charge `$71,895.00`, policy `DMG-RULE-11` |
| Q04 | kpi_definitions | Recoverable Now vs Recovery Secured definitions (`AT_RISK` + expected recovery + deadline vs filed ledger) |
| Q05 | carrier_leakage | Pacifica `$63,176.65` highest carrier leakage |
| Q06 | open_kpis | 18 open cases, `$27,139.45` recoverable now |
| Q07 | deadline_watch | 6 deadline-critical cases, `$11,159.45` |
| Q08 | case_detail | `RCO-2026-0090`: 1 day left, `$1,155.00`, `DMG-RULE-04` |
| Q09 | audit_scope | `$2,396,380.53` billed, 1,434 invoices |
| Q10 | evidence_pack | invoice copy, bill of lading, gate-out/empty-return log, tariff sheet |

**Method:** grounded runs go through `AsyncAgentBridge` (fresh session per question, 180 s timeout); ungrounded runs call the same model with no tools and `temperature=0`, system prompt "answer from your own knowledge; if you do not know exact figures, give your best estimate." Both are graded by the same rubrics. Reports are written to `eval/results/latest.json` (gitignored) plus a UTC-timestamped copy.

### Live results (this repository's verified run)

Run `eval_20261225T093835Z.json` (copied to `eval/results/latest.json`), `gemini-3.8-flash`, `global`, 2026-12-25. Grounded: 20 tool calls, 154.4 s total; ungrounded: 90.9 s total.

| ID | Topic | Grounded | Tools | Grounded s | Ungrounded | Ungrounded s |
|---|---|---|---:|---:|---|---:|
| Q01 | contract_terms | PASS | 6 | 18.7 | PASS* | 11.3 |
| Q02 | regional_leakage | PASS | 1 | 11.3 | FAIL | 10.5 |
| Q03 | root_cause | PASS | 1 | 17.6 | FAIL | 11.3 |
| Q04 | kpi_definitions | PASS | 3 | 15.8 | FAIL | 10.1 |
| Q05 | carrier_leakage | PASS | 1 | 11.3 | FAIL | 11.8 |
| Q06 | open_kpis | PASS | 1 | 8.9 | FAIL | 9.1 |
| Q07 | deadline_watch | PASS | 2 | 14.4 | FAIL | 8.2 |
| Q08 | case_detail | PASS | 1 | 9.7 | FAIL | 6.0 |
| Q09 | audit_scope | PASS | 2 | 35.5 | FAIL | 5.6 |
| Q10 | evidence_pack | PASS | 2 | 11.2 | FAIL | 7.0 |
| | **Total** | **10/10 = 100.0%** | **20** | **154.4** | **1/10 = 10.0%** | **90.9** |

\* Q01's ungrounded "pass" is a keyword-rubric false positive: it guessed "Pacifica Shipping … Swire Shipping" with "3 to 4 working days" demurrage and "5 to 7 calendar days" detention, which happens to satisfy `\b5\b`, `\b7\b`, and `calendar days` while being wrong on demurrage free days and holiday exclusion. The grounded run used `policy_search` + `wh_get_carrier_contract` + `policy_lookup` and returned 5/7 days, `holiday_excluded = 0`, $210/$165, 90-day window. A prior run before adding `wh_get_carrier_contract` to `policy_guardian_toolset` scored 9/10 (Q01 failed after 29 fruitless policy searches in 163.1 s — see section 4).

**What the result means:** the model did not "know" any of these numbers — none exist outside this repo. With tools it fetched each figure from SQLite through MCP Toolbox and cited policy refs. Without tools it guessed other companies' tariff terms and generic definitions, scoring zero on private-data questions (and the only "pass" was accidental). Grounding is not a prompt trick here; it is the only path to the right answer.

**Resetting after the demo:** if a dispute was filed, run the reset (stop Toolbox → `python data/generate_dwellguard_data.py --as-of 2026-12-25` → render → restart) before re-running the live eval.

---

## 8. Regenerate Diagrams & Validate

```bash
.venv/bin/python docs/render_diagrams.py        # writes the 3 PNGs under docs/images/
python3 tests/validate_project.py
```

`docs/render_diagrams.py` uses Pillow and local fonts (Segoe UI on Windows, DejaVu Sans on Linux) to draw deterministic 1600×900 diagrams in the Google palette. Re-run it if you change architecture labels or snapshot numbers shown in the diagrams.

What `tests/validate_project.py` checks (6 groups):

1. AST compilation of all Python modules + Toolbox template render (no unresolved placeholders).
2. Toolbox YAML schema: 4 SQLite sources, 13 tools = 12 read-only (with `readOnlyHint: true`, no DML/DDL keywords, SELECT/WITH start) + 1 write tool on `ops-action-source` (with `AT_RISK` + `READY` predicates and `RETURNING`), 4 toolsets covering all tools, action toolset containing only `ops_file_dispute`.
3. Dataset integrity: counts, sums, top region/carrier/issue, contracts, status counts, 175 cases == invoices ≥ $400, open/critical sums, ledger sum == FILED+RECOVERED expectations, first open case, both triggers, FTS5 hits, CSVs, and agreement between `dataset_summary.json` and `eval_facts.json`.
4. Shell scripts: shebang, strict mode, `--condition=None` on IAM bindings, `bash -n` when a real POSIX bash is available, Dockerfile/entrypoint content, `.dockerignore`.
5. Docs/assets: required files, 3 diagrams, 10 policy docs, OKF bundle, golden set regex validity, blog references and `Gemini Enterprise Agent Platform` branding (no retired brand names), guided skill stages/gates, troubleshooting topics, standalone skill content.
6. Zero-secret scan (API keys, private keys, tokens, corporate email, local user paths) and git hygiene (ignored/untracked `.env`, DBs, rendered config, binaries, eval results).

---

## 9. Deploy to Cloud Run

```bash
./infra/03_deploy_cloud_run.sh
```

Behind the scenes:

1. Creates a dedicated runtime service account (`dwellguard-cmd-sa@<PROJECT_ID>.iam.gserviceaccount.com`) and grants `roles/aiplatform.user`, `roles/serviceusage.serviceUsageConsumer`, `roles/logging.logWriter` with `--condition=None`.
2. `gcloud run deploy dwellguard-command-center --source . --region us-central1 --service-account ... --allow-unauthenticated --memory 1Gi --cpu 1 --timeout 300 --min-instances 0 --max-instances 2 --set-env-vars ...` (see the script for exact values: `GOOGLE_CLOUD_LOCATION=global`, `GEMINI_MODEL=gemini-3.8-flash`, `TOOLBOX_URL=http://127.0.0.1:5000`, `DWELLGUARD_DATA_DIR=/app/data`).
3. Cloud Build builds `Dockerfile`: Python 3.12-slim, downloads the official MCP Toolbox v1.19.0 linux/amd64 binary, installs requirements, copies `app/`, `dwellguard_agent/`, `toolbox/`, `data/` (generator + facts), `policy/`, and **regenerates the deterministic SQLite DBs + CSVs inside the image** via `RUN python3 /app/data/generate_dwellguard_data.py --as-of 2026-12-25` (they are gitignored, so a clean clone deploys identically), then copies `entrypoint.sh`.
4. Container start (`entrypoint.sh`): renders `/tmp/tools.yaml` with `/app/data`, starts `toolbox --address 127.0.0.1 --port 5000 --disable-reload`, waits up to 30 s for the port, then `exec streamlit run /app/app/command_center.py --server.port="$PORT" --server.address=0.0.0.0 --server.headless=true`.

**Verify the deployment:**

```bash
SERVICE_URL=$(gcloud run services describe dwellguard-command-center --region us-central1 --format='value(status.url)')
curl -s -o /dev/null -w "%{http_code}\n" "$SERVICE_URL"      # expect 200
gcloud run services logs read dwellguard-command-center --region us-central1 --limit 60
```

Open the URL, confirm the 4 KPI cards (`18 cases`, `$209.1K`, `6 cases`, `$106.1K`), ask "What are our contract free-time rules?" and then "File a dispute for RCO-2026-0090 now" to see the same closed loop in the cloud. Cold starts take roughly 10–30 s.

**Notes:**

- Because data is synthetic, `--allow-unauthenticated` is used for easy review. For any real data, remove that flag, grant `roles/run.invoker` explicitly, and keep the dataset in a shared durable database (the per-instance SQLite copy is demo-only).
- Cost: Cloud Run scales to zero; you pay only for requests/builds and Gemini calls. Run the cleanup when done.

**Cleanup:**

```bash
./infra/99_cleanup.sh     # deletes the Cloud Run service and the runtime service account only
```

---

## 10. Publish to GitHub & Submit

```bash
# Ensure pristine data, then validate once more:
#   stop Toolbox -> python data/generate_dwellguard_data.py --as-of 2026-12-25 -> render -> restart
git init
git add -A
git status              # confirm .env, .venv, tools.yaml, logs, eval/results are NOT staged
git commit -m "DwellGuard Command Center: Project 5 extension for D&D leakage recovery (Skill Ville submission)"
gh repo create dwellguard-command-center --public --source . --push
```

> Generated SQLite DBs and CSVs are gitignored and never committed. The generator (`data/generate_dwellguard_data.py --as-of 2026-12-25`) rebuilds the pristine snapshot locally, `tests/validate_project.py` runs it automatically on a fresh clone when DBs are missing, and the Docker build runs it inside the image. Never commit `.env`, rendered `tools.yaml`, `toolbox.exe`, logs, or `eval/results/`.

### Skill Ville submission checklist

- [ ] **Extended repository** is public on GitHub with README, AGENTS.md, LICENSE, diagrams, and the extended Project 5 pattern.
- [ ] **Agent Skill** — guided lab skill (`.agents/skills/dwellguard-recovery-lab/SKILL.md` + troubleshooting) and standalone reusable skill (`skills/byod-leakage-recovery-agent/SKILL.md`).
- [ ] **Hands-on technical blog** — [`docs/BLOG_POST.md`](BLOG_POST.md) with live evaluation numbers and diagrams.
- [ ] `python3 tests/validate_project.py` passes (zero secrets; all checks green).
- [ ] Live eval report saved (`eval/results/latest.json`, not committed).
- [ ] Cloud Run URL live and verified (`SERVICE_URL` above), or note if you chose local-only.
- [ ] Submit via https://goo.gle/skill-ville-challenge and claim credits/check rules at https://codevipassana.dev.

---

## 11. Manual Verification Checklist (What Was Actually Run for This Submission)

| Check | Result |
|---|---|
| `data/generate_dwellguard_data.py` deterministic build | 1,434 invoices · $2,396,380.53 billed · $209,090.53 leakage (8.73%) · 18 open / $27,139.45 · 6 critical / $11,159.45 · 98 ledger / $106,107.05 |
| MCP Toolbox v1.19.0 startup | 4 sources, 13 tools, 5 groups (4 toolsets + default), loopback :5000 |
| Direct tool checks | All 12 read-only tools returned valid rows (`policy_search`, `policy_lookup`; `wh_get_leakage_by_region`, `wh_get_carrier_scorecard`, `wh_get_issue_breakdown`, `wh_get_carrier_contract`, `wh_get_invoice_audit`; `ops_get_recovery_kpis`, `ops_list_open_cases(region='ALL')`, `ops_get_case_details`, `ops_build_evidence_pack`, `ops_get_recovery_ledger`); FTS `snippet()` fixed to 6 args; atomic `ops_file_dispute` verified: RCO-2026-0090 filed, repeat/closed/unknown return null with no side effects; DB regenerated after tests |
| ADK live multi-agent tests | policy question (with contract lookup), leakage question, and filing question all succeeded via `AsyncAgentBridge` |
| Live grounded vs ungrounded eval | **10/10 grounded (100.0%)** with **20 live tool calls** across 10 questions (154.4 s total) vs **1/10 ungrounded (10.0%)** (90.9 s total); the single ungrounded pass (Q01) is a keyword-rubric false positive and is documented in the blog. Prior run before the toolset fix: 9/10. Report: `eval/results/latest.json` (`eval_20261225T093835Z.json`) |
| Headless Streamlit `AppTest` | 0 exceptions; KPI cards `18 cases / $209.1K / 6 cases / $106.1K`; 3 tabs; starter button `⚡ File dispute for RCO-2026-0090` |
| `tests/validate_project.py` | **ALL DWELLGUARD COMMAND CENTER VALIDATION CHECKS PASSED** — 6/6 groups; 66 files scanned for secrets; shell `bash -n` skipped on this Windows host (structural fallback, no POSIX bash) |
| Cloud Run deploy | Final revision **`dwellguard-command-center-00003-kvh`** serving 100% of traffic in `us-central1`; URL `https://dwellguard-command-center-616328140791.us-central1.run.app` (`/_stcore/health` → HTTP 200, `/` → HTTP 200). Logs: MCP Toolbox 1.19.0 inside the container (`Initialized 4 sources`, `Initialized 13 tools`, `Initialized 5 groups`, `Server ready to serve!`) + Streamlit on `$PORT`. The clean-clone-safe image regenerates the deterministic SQLite dataset at build time. Revisions `00001-plf` and `00002-kwh` also served traffic earlier. |
| UI readability (dark-preference browser) | `.streamlit/config.toml` pins Streamlit to `base = "light"` (copied into the image) and `app/command_center.py` adds contrast guards for chat messages, chat input, region dropdown, tabs, code pills and expanders. Verified in headless Chrome with `color_scheme="dark"` against the live URL: chat paragraph `rgb(32, 33, 36)` on white, chat input text dark ink, code pill `#B3261E` on `#F1F3F4`, 0 console errors, readable screenshot. |

For known failure modes and fixes (module import path, Windows DB locks, WSL bash stub, model 404s, quota project errors, duplicate tool shadowing, `/api/version` 410, null write results, context cache warning, healthcheck issues), see [`.agents/skills/dwellguard-recovery-lab/references/troubleshooting.md`](../.agents/skills/dwellguard-recovery-lab/references/troubleshooting.md).
