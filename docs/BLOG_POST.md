# DwellGuard Command Center: Closing the Loop on Ocean-Freight Demurrage & Detention Leakage with Google ADK, MCP Toolbox, and Local-First SQLite

> **Hands-on technical blog — Skill Ville Challenge submission**
> **Extension of Project 5 (ADK + MCP Toolbox Multi-Agent App)** · Stack: **Gemini Enterprise Agent Platform** (`gemini-3.8-flash`) · Google ADK · MCP Toolbox for Databases v1.19.0 · SQLite + FTS5 · Streamlit + Plotly · Cloud Run
>
> Repo: `dwellguard-command-center` · Guide: [`docs/IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md) · Live eval snapshot: `eval/results/latest.json`

---

## 1. The money hiding in a demurrage invoice

Every importer that moves goods in ocean containers pays **demurrage** and **detention (D&D)**:

- **Demurrage** — the container sits at the terminal past its contracted **free days** before pickup.
- **Detention** — the container is picked up, then held outside the port past its contracted **free days** before empty return.

Carriers bill these charges manually against contracts that each define their own free-day counts, calendar-vs-business-day math, terminal-holiday exclusions, port-closure waivers, rate caps, and dispute windows. The result is a quiet, high-dollar leakage stream:

- free days never deducted (`FREE_TIME_NOT_APPLIED`)
- weekends and terminal holidays charged on contracts that explicitly exclude them (`HOLIDAY_WEEKEND_COUNTED`)
- detention clocks started before gate-out (`DETENTION_STARTS_EARLY`)
- duplicate invoices (`DUPLICATE_CHARGE`), rate-cap breaches (`RATE_CAP_BREACH`)
- waivers never netted (`WAIVER_NOT_NETTED`, `PORT_CLOSURE_WAIVER`)

Most D&D analytics stop at a spreadsheet and a report. The gap between **spotting** leakage and **filing the dispute before the deadline** is where the money is actually lost.

**DwellGuard Command Center** closes that gap in one tab: a governed **Policy Context Set** → **invoice audit analytics** → **live recovery queue** → **one gated write action** that files a dispute, atomically appends an immutable ledger row, flips the case to `FILED`, and refreshes the KPIs.

![DwellGuard Command Center architecture](images/arch_dwellguard_command_center.png)

---

## 2. Why extend Project 5 — and what changed

Project 5 (*ADK + MCP Toolbox Multi-Agent App*) established a strong control-plane pattern: a **Google ADK** multi-agent team on Cloud Run, wired through **MCP Toolbox for Databases** to four data layers, with least-privilege toolsets and one guarded write tool. Its *AuraRetail Executive Command Center* demo ran on provisioned Google Cloud services (BigQuery, AlloyDB, BigLake/Iceberg, Dataplex).

DwellGuard keeps the **multi-agent, least-privilege, guarded-action architecture** and changes the domain, dataset, and storage:

| Dimension | Project 5 reference | DwellGuard extension |
|---|---|---|
| Domain | Retail data analytics | **Ocean-freight Demurrage & Detention leakage recovery** (rarely automated, cash-recoverable) |
| Data layer | Provisioned BigQuery / AlloyDB / BigLake / Dataplex | **Local-first SQLite** (3 DBs) via MCP Toolbox `type: sqlite` — zero DB provisioning |
| Dataset | Sample retail data | **Own deterministic synthetic dataset** (1,434 invoices, 4 carriers, 175 cases, 98 ledger rows, 10 governed policies) |
| Policy grounding | Context docs in Dataplex | **Policy Context Set** (`dwellguard_policy.db` + SQLite **FTS5**) + an **OKF v0.2 context bundle** |
| Write action | (Reference) | **`ops_file_dispute`** — the only write tool, guarded in SQL *and* by SQLite triggers |
| Proof | Manual walkthrough | **10-question grounded vs. ungrounded eval harness** + zero-dependency validator |
| Reusable IP | Lab pattern | **Guided lab Agent Skill** (Stages 0–5) + **standalone BYOD skill** for other datasets |

The result is portable: the whole stack runs on a laptop or Cloud Shell with no database instances to create or pay for, and deploys to Cloud Run from source.

---

## 3. The dataset: a deterministic synthetic D&D world

`data/generate_dwellguard_data.py` is the single source of truth. It is deterministic (fixed seed, pinned snapshot date `2026-12-25`) and writes three SQLite databases plus CSVs and facts JSON:

| Database | Tables | Contents |
|---|---|---|
| `data/dwellguard_wh.db` | `invoices`, `containers`, `carrier_contracts`, `carriers` | 1,434 audited invoices across 1,400 containers, 4 carriers, 3 regions (APAC, Europe, North America) |
| `data/dwellguard_ops.db` | `recovery_cases`, `recovery_actions`, `ops_meta` + 2 triggers | 175 recovery cases, 98-row immutable ledger, snapshot metadata (`as_of_date = 2026-12-25`, `min_case_usd = 400.0`) |
| `data/dwellguard_policy.db` | `policy_docs`, `policy_chunks`, FTS5 `policy_search_idx` | 10 governed markdown policies (`policy/`), chunked into 30 sections full-text indexed |

**Carrier contracts (fictional carriers):**

| Carrier | Free demurrage | Free detention | Rates (dem/det) | Dispute window | Weekends/holidays excluded? |
|---|---|---|---|---|---|
| Oceanic Line | 4 | 5 | $185 / $145 | 60 days | **Yes** (`holiday_excluded = 1`) |
| Pacifica Container Line | 5 | 7 | $210 / $165 | 90 days | **No** — calendar days (`0`) |
| Nordsee Lines | 3 | 4 | $195 / $150 | 45 days | No (`0`) |
| Atlas Maritime | 4 | 6 | $175 / $135 | 75 days | **Yes** (`1`) |

**How cases are opened:** every invoice with `overcharge_usd >= 400` (from `DMG-POL-2026-01`) opens one recovery case — 175 cases. Each case carries a root cause, governing `policy_ref`, deadline, evidence status, and state (`AT_RISK` 18 · `FILED` 33 · `RECOVERED` 65 · `EXPIRED` 59). Historical `FILED` and `RECOVERED` cases are backed by 98 ledger rows totalling **$106,107.05** — the "Recovery Secured" figure.

### Pristine snapshot at a glance (`as_of_date = 2026-12-25`)

| Metric | Value |
|---|---|
| Invoices audited | **1,434** |
| Audit scope (billed) | **$2,396,380.53** |
| Identified leakage | **$209,090.53 (8.73%)** |
| Top leakage region | **APAC — $90,874.37** |
| Top leaking carrier | **Pacifica Container Line — $63,176.65** |
| Top root cause | **Duplicate charge — $71,895.00** across 34 lines (`DMG-RULE-11`) |
| Open at-risk cases / Recoverable Now | **18 cases / $27,139.45** |
| Deadline-critical (≤ 7 days) | **6 cases / $11,159.45** |
| Ledger | **98 filed disputes / $106,107.05 secured** |
| First open case (deadline, then `case_id`) | **RCO-2026-0090** — Pacifica, APAC, `FREE_TIME_NOT_APPLIED`, `DMG-RULE-04`, 1 day left, **$1,155.00** |

The generator computes every fact from the rows it writes and emits `data/eval_facts.json` as the ground truth for tests and evaluation.

---

## 4. MCP Toolbox configuration: schema-first tools, least-privilege toolsets

`toolbox/tools.template.yaml` is a multi-document YAML file (MCP Toolbox v1.19.0) rendered by `toolbox/render_tools_yaml.py` into the gitignored `toolbox/tools.yaml`. It defines **4 SQLite sources**, **13 tools**, and **4 toolsets**:

```yaml
kind: source
name: policy-source
type: sqlite
database: "{{DATA_DIR}}/dwellguard_policy.db"
---
kind: source
name: warehouse-source
type: sqlite
database: "{{DATA_DIR}}/dwellguard_wh.db"
---
kind: source
name: ops-readonly-source
type: sqlite
database: "{{DATA_DIR}}/dwellguard_ops.db"
---
kind: source
name: ops-action-source
type: sqlite
database: "{{DATA_DIR}}/dwellguard_ops.db"
```

**12 read-only tools** (`annotations.readOnlyHint: true`, `idempotentHint: true`, SELECT/WITH only, parameterized):

| Tool | Source | What it answers |
|---|---|---|
| `policy_search(query)` | `policy-source` | Ranked FTS5 matches (`snippet(policy_search_idx, 3, '[', ']', '…', 28)`) with `policy_ref`, section, highlight |
| `policy_lookup(policy_ref)` | `policy-source` | Full ordered sections of one governed policy |
| `wh_get_leakage_by_region()` | `warehouse-source` | Invoices, billed, leaked, recoverable, error rate by region |
| `wh_get_carrier_scorecard()` | `warehouse-source` | Carrier-level invoices, billed, leaked, leakage rate |
| `wh_get_issue_breakdown()` | `warehouse-source` | Root cause, governing `policy_ref`, lines, leaked USD, avg overcharge |
| `wh_get_carrier_contract(carrier_ref)` | `warehouse-source` | Free days, rates, caps, window, `holiday_excluded` |
| `wh_get_invoice_audit(invoice_id)` | `warehouse-source` | Invoice audit trail + container timeline |
| `ops_get_recovery_kpis()` | `ops-readonly-source` | Open cases, recoverable now, critical ≤ 7 days, ledger count/sum, as-of date |
| `ops_list_open_cases(region)` | `ops-readonly-source` | Open cases ordered by deadline then `case_id`, with days left and priority |
| `ops_get_case_details(case_id)` | `ops-readonly-source` | One case with evidence pack and timestamps |
| `ops_build_evidence_pack(case_id)` | `ops-readonly-source` | Evidence summary and `eligible_to_file` (1/0) |
| `ops_get_recovery_ledger()` | `ops-readonly-source` | Latest 25 immutable ledger rows |

**Exactly one write tool**, isolated on `ops-action-source` and exposed only through `recovery_ops_action_toolset`:

```yaml
kind: tool
name: ops_file_dispute
type: sqlite-sql
source: ops-action-source
statement: |
  INSERT INTO recovery_actions (case_id, action_type, recovery_amount_usd, basis_code,
                                policy_ref, actor_id, created_at)
  SELECT rc.case_id, 'FILE_DISPUTE', rc.expected_recovery_usd, rc.basis_code,
         rc.policy_ref, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM recovery_cases rc
  WHERE rc.case_id = ?
    AND rc.case_status = 'AT_RISK'
    AND rc.evidence_status = 'READY'
    AND date(rc.deadline_date) >= date((SELECT value FROM ops_meta WHERE key = 'as_of_date'))
    AND NOT EXISTS (SELECT 1 FROM recovery_actions ra WHERE ra.case_id = rc.case_id)
  RETURNING case_id, action_type, recovery_amount_usd, basis_code, policy_ref, actor_id, created_at;
annotations:
  readOnlyHint: false
  destructiveHint: false
  idempotentHint: false
```

**Four toolsets, mapped 1:1 to the agents:**

| Toolset | Tools | Consumed by |
|---|---|---|
| `policy_guardian_toolset` | `policy_search`, `policy_lookup`, `wh_get_carrier_contract` | Policy & Contract Guide |
| `leakage_analyst_toolset` | 5 warehouse tools | Leakage Analyst |
| `evidence_auditor_toolset` | 5 ops read tools | Recovery Ops (read side) |
| `recovery_ops_action_toolset` | **`ops_file_dispute` only** | Recovery Ops (write side) |

`recovery_ops_action_toolset` deliberately contains *only* the write tool, so the Recovery Ops agent's two toolsets never overlap (duplicate tool names shadow each other in ADK). `tests/validate_project.py` enforces that invariant.

### The guardrail is in the database, not the prompt

`dwellguard_ops.db` carries two SQLite triggers:

- **`trg_recovery_actions_guard`** (`BEFORE INSERT`): rejects any ledger insert unless the target case is `AT_RISK`, `evidence_status = 'READY'`, unexpired against `ops_meta.as_of_date`, and not already in the ledger.
- **`trg_recovery_actions_apply`** (`AFTER INSERT`): flips the case to `FILED` and stamps `filed_at` in the **same transaction**.

`ops_file_dispute` itself returns **zero rows** on repeats, closed/expired cases, missing IDs, or ineligible evidence — no error, no partial state, no ledger row. The agent instruction and the SQL and the triggers all enforce the same rule independently.

---

## 5. Four ADK agents, one orchestrator

`dwellguard_agent/agent.py` builds the hierarchy with `google-adk` 2.x and `toolbox-adk`:

```
dwellguard_command_agent (orchestrator — routes via transfer_to_agent, synthesizes)
├── policy_guardian_agent   → policy_guardian_toolset   (read-only)
├── leakage_analyst_agent   → leakage_analyst_toolset   (read-only)
└── recovery_ops_agent      → evidence_auditor_toolset + recovery_ops_action_toolset
```

![Multi-agent and toolset flow](images/multi_agent_mcp_flow.png)

**Instruction guardrails that made the difference in testing:**

- *Ground everything:* "Always call tools before answering. Never invent, estimate, or recall figures." — mirrors the UI's "Grounded numbers only" rule.
- *Translate codes:* `AT_RISK → open & recoverable`, `READY → evidence pack complete`, `FREE_TIME_NOT_APPLIED → free time not applied`.
- *Write only on explicit user request naming a case ID:* "ONLY call `ops_file_dispute(case_id=...)` when the user has explicitly asked to file a dispute for a specific case ID. Never invent a case ID. If the user says 'file a dispute' without an ID, call `ops_list_open_cases` and ask which case to file."
- *Inspect before writing and verify after:* call `ops_get_case_details` / `ops_build_evidence_pack` first (confirm `AT_RISK`, `READY`, `eligible_to_file = 1`, deadline not passed), then call `ops_file_dispute`, then re-read `ops_get_recovery_kpis` and `ops_get_recovery_ledger` and report the delta. If the write returns `null`, say it could not be filed and explain why.
- *No fabricated success:* never claim a dispute was filed without a row returned by `ops_file_dispute`.

`dwellguard_agent/runtime.py` bridges Streamlit to ADK with a persistent background `asyncio` event loop (`AsyncAgentBridge`), runs every question in a fresh ADK session, and walks events to collect invoked agents, tool calls, and final text. `fetch_dashboard_snapshot()` uses `ToolboxSyncClient` for direct read-only KPI/queue/ledger loading.

---

## 6. The command center UI

`app/command_center.py` is a single-tab Google-colored Streamlit app:

- **Top strip:** Google 4-color bar, title, **↻ Refresh** button, and a **Control Plane** ribbon with 5 chips (Policy Context, Leakage Warehouse, Recovery Ops Live, Gated Action, ADK Multi-Agent) that light up when tools are used.
- **Four KPI cards**, each tagged with the data layer behind it: Open At-Risk Cases (`18 cases` · `$27,139.45 recoverable now`), Leakage Found in Audit Scope (`$209.1K` · `8.7% of $2.40M billed · 1,434 invoices`), Deadline Watch (`6 cases` · `$11,159.45`), Recovery Secured (`$106.1K` · `98 disputes filed · 65 recovered`).
- **Three tabs:** *Live Recovery Queue* (region filter, stacked bar by region & priority, queue table with days left and next step), *Leakage by Region & Carrier* (region chart, carrier scorecard, root-cause table with policy refs), *Filed Disputes Ledger* (latest 25 immutable entries).
- **Copilot pane:** 4 dynamic starter buttons, chat history with agent badges, and a "Behind the scenes · N live data check(s)" expander listing every tool call tagged **Read-only** or **Verified Action**. When the gated write fires, a green banner reports the exact KPI delta; otherwise a warning banner says nothing changed.

All starter labels are dynamic: the fourth reads the first open case from `ops_list_open_cases`, which is ordered by `deadline_date ASC, case_id ASC` so it deterministically points at **RCO-2026-0090**.

---

## 7. The closed loop, live

![Closed-loop gated action](images/closed_loop_gated_action.png)

Say (or click) **"File dispute for RCO-2026-0090 now"**:

| Step | What happens |
|---|---|
| 1. Ask | User names `RCO-2026-0090` explicitly. No ID → agent lists open cases and asks |
| 2. Inspect | `ops_get_case_details` + `ops_build_evidence_pack` confirm `AT_RISK`, `READY`, `eligible_to_file = 1`, deadline `2026-12-26`, 1 day left |
| 3. Gated action | `ops_file_dispute(case_id='RCO-2026-0090', actor_id='adk-gemini-copilot')` on the action source |
| 4. SQLite transaction | `trg_recovery_actions_guard` lets the insert through; ledger row appended; `trg_recovery_actions_apply` flips case → `FILED`; all-or-nothing |
| 5. Report & refresh | `ops_get_recovery_kpis()` + `ops_get_recovery_ledger()`; UI banner; queue and ledger reload |

**Measured before → after** (verified live against `dwellguard_ops.db`, then regenerated to pristine):

| Metric | Before | After | Delta |
|---|---|---|---|
| Open at-risk cases | 18 | 17 | −1 |
| Recoverable Now | $27,139.45 | $25,984.45 | −$1,155.00 |
| Filed disputes (ledger rows) | 98 | 99 | +1 |
| Recovery Secured | $106,107.05 | $107,262.05 | +$1,155.00 |

A repeat call for the same case returns `null` (the `NOT EXISTS` + trigger guard) and adds no row. An expired, closed, unknown, or evidence-not-ready case behaves the same way.

---

## 8. Evaluation: does grounding actually matter?

`eval/golden_questions.jsonl` holds **10 golden business questions** spanning policy rules, regional leakage, root causes, KPI definitions, carrier leakage, open KPIs, deadline watch, case detail, audit scope, and evidence-pack contents. Each question is graded by **required regex groups** (every group must match at least once).

`eval/run_eval.py --mode live` runs each question **twice** with the same model (`gemini-3.8-flash`, through Gemini Enterprise Agent Platform):

- **Grounded:** the full 4-agent ADK team through MCP Toolbox (fresh session per question, 180 s timeout, tool calls recorded).
- **Ungrounded:** a direct model call with no tools and no context (`temperature=0`), system prompt: *"Answer concisely from your own knowledge; if you do not know exact figures, give your best estimate."*

Both answers are graded by the same rubrics. `--mode offline` validates the golden set and rubric machinery with no network.

**Run:** `eval/results/latest.json` — model `gemini-3.8-flash`, location `global`, generated `2026-12-25T09:38:35Z` (`eval_20261225T093835Z.json`). 20 live tool calls across the 10 grounded questions; 154.4 s total grounded latency vs. 90.9 s ungrounded.

| ID | Topic | Grounded | Tools called | Grounded time | Ungrounded | Ungrounded time |
|---|---|---|---:|---:|---|---:|
| Q01 | contract_terms | **PASS** | 6 | 18.7 s | PASS* | 11.3 s |
| Q02 | regional_leakage | **PASS** | 1 | 11.3 s | FAIL | 10.5 s |
| Q03 | root_cause | **PASS** | 1 | 17.6 s | FAIL | 11.3 s |
| Q04 | kpi_definitions | **PASS** | 3 | 15.8 s | FAIL | 10.1 s |
| Q05 | carrier_leakage | **PASS** | 1 | 11.3 s | FAIL | 11.8 s |
| Q06 | open_kpis | **PASS** | 1 | 8.9 s | FAIL | 9.1 s |
| Q07 | deadline_watch | **PASS** | 2 | 14.4 s | FAIL | 8.2 s |
| Q08 | case_detail | **PASS** | 1 | 9.7 s | FAIL | 6.0 s |
| Q09 | audit_scope | **PASS** | 2 | 35.5 s | FAIL | 5.6 s |
| Q10 | evidence_pack | **PASS** | 2 | 11.2 s | FAIL | 7.0 s |
| | **Accuracy** | **10/10 = 100.0%** | **20 tools** | **154.4 s** | **1/10 = 10.0%** | **90.9 s** |

**Grounded accuracy: 10/10 (100.0%) · Ungrounded accuracy: 1/10 (10.0%) · Grounded answers that called ≥ 1 live tool: 10/10.**

\* **The one ungrounded "pass" is a rubric false positive, and worth reading.** Asked for Pacifica Container Line's contract terms, the ungrounded model invented a real-world identity ("Pacifica Shipping … operated under the Swire Shipping group") and guessed "3 to 4 working days" demurrage and "5 to 7 calendar days" detention. The rubric groups (`\b5\b`, `\b7\b`, one of `not excluded` / `calendar days` / `holiday_excluded = 0`) were satisfied by the substring "5 to 7 calendar days" even though the answer is wrong on free demurrage and wrong on weekend exclusion. The grounded run instead called `policy_search`, **`wh_get_carrier_contract`**, and `policy_lookup` (6 tool calls, 18.7 s) and answered: **5 free demurrage days, 7 free detention days, weekends/holidays not excluded (`holiday_excluded = 0`), $210/$165 per day, 90-day dispute window** — citing `DMG-RULE-04`, `DMG-RULE-07`, and `DMG-CTR-2026-PCL`. A stricter rubric (e.g. binding "5" to "demurrage") would likely take ungrounded to 0/10; we report the measured 1/10 and flag the weakness rather than retro-fitting the rubric.

**What the result means:** the model did not "know" any of these numbers — none exist outside this repo. With tools it fetched every figure from SQLite through MCP Toolbox and cited policy refs. Without tools it invented other carriers' tariffs and generic definitions, matching only one question by keyword accident. Grounding is not a prompt trick here; it is the only path to the right answer.

### What happened on the first live run — and why it is a lesson

The very first live grounded run scored **9/10**. The one failure, **Q01** (*"For Pacifica Container Line, how many free days apply to demurrage and to detention, and are weekends and terminal holidays excluded from chargeable days?"*), was revealing:

- The `policy_guardian_agent` instruction cited carrier free days and contract terms, but its toolset (`policy_guardian_toolset`) contained only `policy_search` and `policy_lookup`.
- Policy documents describe the *general* rule — holiday exclusions apply only when a contract says `holiday_excluded = 1` — but the per-carrier values live in the warehouse `carrier_contracts` table.
- The agent therefore ran **29 fruitless policy searches over 163 seconds** and honestly answered that it could not confirm Pacifica's exact free days. It did not hallucinate — the grounding rule held — but the answer was incomplete because the toolset and the instruction disagreed.

**Fix:** add the shared read-only `wh_get_carrier_contract` tool to `policy_guardian_toolset` (and mirror that in the architecture diagram, which now shows 3 read tools for the policy agent). Re-rendered `tools.yaml`, restarted Toolbox, reran the live evaluation. The lesson generalizes: **an agent instruction that references a data point is a promise; if the toolset can't deliver it, the agent will either fail honestly or guess.** Keep instructions, toolsets, diagrams, and validator in sync.

---

## 9. Deploy to Cloud Run

```bash
cp .env.example .env    # set PROJECT_ID, GOOGLE_CLOUD_PROJECT, GEMINI_MODEL=gemini-3.8-flash
./infra/01_enable_apis_and_iam.sh
./infra/03_deploy_cloud_run.sh
./infra/99_cleanup.sh   # tear down when done
```

- `Dockerfile` (Python 3.12-slim) downloads the official **MCP Toolbox v1.19.0** `linux/amd64` binary, installs `requirements.txt`, and copies `app/`, `dwellguard_agent/`, `toolbox/` (template + renderer), `data/` (generator + facts), `policy/`, and `entrypoint.sh`. Because `data/*.db` and `data/csv/` are gitignored generated artifacts, the image **rebuilds the deterministic snapshot inside the build** (`RUN python3 /app/data/generate_dwellguard_data.py --as-of 2026-12-25`), so a deploy from a clean clone is fully reproducible.
- `entrypoint.sh` renders `/tmp/tools.yaml` with `/app/data`, starts **Toolbox on `127.0.0.1:5000`** (loopback only, never exposed), waits for the port, then starts Streamlit on `$PORT` (8080).
- `03_deploy_cloud_run.sh` creates a dedicated runtime service account (`dwellguard-cmd-sa@<PROJECT>.iam.gserviceaccount.com`) with only `roles/aiplatform.user`, `roles/serviceusage.serviceUsageConsumer`, and `roles/logging.logWriter` — each bound with `--condition=None` — and runs `gcloud run deploy --source .` with `GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_LOCATION=global`, `GEMINI_MODEL`, `TOOLBOX_URL=http://127.0.0.1:5000`, `DWELLGUARD_DATA_DIR=/app/data`.
- For a synthetic demo, `--allow-unauthenticated` keeps review easy. For real data: use `--no-allow-authenticated`, grant `roles/run.invoker`, and move the Ops DB to a shared server (SQLite on Cloud Run is per-instance and ephemeral — fine for a demo, not for multi-user writes).

---

## 10. Reproduce it

```bash
git clone <your-fork-url> dwellguard-command-center
cd dwellguard-command-center
cp .env.example .env    # edit PROJECT_ID / GOOGLE_CLOUD_PROJECT / GEMINI_MODEL
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python3 tests/validate_project.py           # 6 groups: AST, YAML, dataset, shell, docs, secrets
python3 eval/run_eval.py --mode offline     # rubric sanity, no network
./infra/01_enable_apis_and_iam.sh
./infra/02_run_local.sh                     # dataset + Toolbox + Streamlit on :8080
# (second terminal)
source .env && python3 eval/run_eval.py --mode live --model gemini-3.8-flash
```

The zero-dependency validator (`tests/validate_project.py`) checks: AST compilation of all Python modules and the Toolbox renderer; the YAML schema (4 SQLite sources, 13 tools — 12 read-only with `readOnlyHint: true` and no DML/DDL, 1 write on the action source with `AT_RISK` + `READY` predicates and `RETURNING`; 4 toolsets covering every tool; action toolset only `ops_file_dispute`); the dataset snapshot (counts, sums, top region/carrier/root cause, status counts, 175 cases = invoices ≥ $400, ledger reconciliation, first open case, triggers, FTS5 hit, CSVs, facts JSON); shell scripts (`--condition=None`, `bash -n` when a POSIX bash exists) and Dockerfile/entrypoint; docs, skills, OKF bundle, golden set, branding; and a zero-secret scan plus git hygiene.

---

## 11. Takeaways

1. **A rarely automated domain is a strong moat.** D&D recovery is boring, high-dollar, and policy-heavy — exactly the kind of work a governed multi-agent app can own end to end.
2. **Local-first is a feature, not a shortcut.** Three SQLite files + FTS5 + triggers give an analyst a zero-provisioning, reproducible demo that still exercises the full MCP Toolbox + ADK control plane.
3. **Least privilege is designed, then tested.** 12 read-only tools with `readOnlyHint: true`, one write tool alone in its own toolset, eligibility predicates in the SQL, and triggers in the database. The validator fails if that shape slips.
4. **Grounding is provable.** Running the same model with and without tools over 10 private-data questions turns "RAG works better" into a number.
5. **Every agent instruction referencing data is a toolset requirement.** Q01's 163-second honest failure is the best lesson in the repo: a missing read tool makes a grounded agent useless, not dishonest.
6. **Database-enforced guardrails beat prompt-only guardrails.** The agent can be talked out of a prompt; a `BEFORE INSERT` trigger cannot.

---

## Links

- **Guided lab Agent Skill:** [`.agents/skills/dwellguard-recovery-lab/SKILL.md`](../.agents/skills/dwellguard-recovery-lab/SKILL.md) (+ [troubleshooting](../.agents/skills/dwellguard-recovery-lab/references/troubleshooting.md))
- **Standalone BYOD skill:** [`skills/byod-leakage-recovery-agent/SKILL.md`](../skills/byod-leakage-recovery-agent/SKILL.md)
- **Implementation guide:** [`docs/IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md)
- **Project agent rules:** [`AGENTS.md`](../AGENTS.md)
- **Skill Ville Challenge:** https://goo.gle/skill-ville-challenge
