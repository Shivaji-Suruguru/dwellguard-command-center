# DwellGuard Command Center — Multi-Agent Demurrage & Detention Recovery Desk

> **Skill Ville Challenge submission · Extension of Project 5 (ADK + MCP Toolbox Multi-Agent App)**
>
> **Google ADK Multi-Agent Team · MCP Toolbox for Databases · Gemini Enterprise Agent Platform · Cloud Run · Local-first SQLite + FTS5 · Synthetic ocean-freight D&D dataset**
>
> **Live demo:** https://dwellguard-command-center-616328140791.us-central1.run.app (synthetic data, public for review)

![DwellGuard Command Center architecture](docs/images/arch_dwellguard_command_center.png)

---

## What This Is

**DwellGuard Command Center** extends Project 5's *AuraRetail Executive Command Center* pattern to a **new, rarely-automated, high-dollar back-office domain**: **ocean-freight Demurrage & Detention (D&D) invoice recovery**.

Ocean carriers bill importers demurrage (container sitting at the terminal past free time) and detention (container held outside the port past free time). Billing errors on these invoices are routine — free days not deducted, weekends and terminal holidays counted on contracts that exclude them, port-closure waivers ignored, detention clocks started before gate-out, duplicate invoices, rate-cap breaches — yet most importers recover them with spreadsheet archaeology. DwellGuard turns that into a governed, one-tab, multi-agent workflow:

1. **Spot** — Four plain-English KPI cards tagged with the data layer behind them: open at-risk cases, identified leakage, deadline-critical cases, and recovery secured.
2. **Ask** — A 4-agent Google ADK team, wired through MCP Toolbox to 4 least-privilege toolsets (12 read-only tools + **one** gated write tool), grounded in a governed Policy Context Set and a deterministic invoice-audit dataset.
3. **File & Refresh (closed loop)** — The user names a case; the Recovery Ops agent inspects eligibility, calls `ops_file_dispute`, SQLite triggers atomically append an immutable ledger row and flip the case to `FILED`, and the UI refreshes the KPIs and ledger live.

### Snapshot at a Glance (`as_of_date = 2026-12-25`)

| Metric | Value |
|---|---|
| Invoices audited (synthetic) | **1,434** |
| Audit scope (billed) | **$2,396,380.53** |
| Identified D&D leakage | **$209,090.53 (8.73%)** |
| Top leakage region | **APAC — $90,874.37** |
| Top leaking carrier | **Pacifica Container Line — $63,176.65** |
| Top root cause | **Duplicate charge — $71,895.00 (34 lines, DMG-RULE-11)** |
| Open at-risk cases / Recoverable Now | **18 cases / $27,139.45** |
| Deadline watch (≤ 7 days) | **6 cases / $11,159.45** |
| Ledger | **98 filed disputes / $106,107.05 Recovery Secured** |
| Case lifecycle | 18 `AT_RISK` · 33 `FILED` · 65 `RECOVERED` · 59 `EXPIRED` |
| First open case | **RCO-2026-0090** — Pacifica, APAC, free time not applied, **1 day left**, **$1,155.00**, `DMG-RULE-04` |

All values come from `data/eval_facts.json` and live MCP Toolbox results. The dataset is fully synthetic and generated deterministically by `data/generate_dwellguard_data.py`.

---

## Why This Extension Matters

- **Rarely used, highly effective:** most D&D analytics stop at reporting. This app closes the loop from governed policy → audit analytics → live queue → a single guarded write action that recovers cash.
- **Local-first, portable, zero-database provisioning:** Project 5 demonstrated the 4-agent / 4-toolset / single-write-action pattern on AlloyDB, BigQuery, BigLake Iceberg, and Dataplex. DwellGuard keeps the exact same control-plane shape but replaces those provisioned services with three portable **SQLite** databases (`dwellguard_wh.db`, `dwellguard_ops.db`, `dwellguard_policy.db`) and MCP Toolbox's `sqlite` source. Anyone can run the whole stack on a laptop or Cloud Shell with zero external database setup.
- **Own dataset:** a deterministic generator builds 1,400 containers, 1,434 audited invoices, 4 carrier contracts, 175 recovery cases, 98 historical ledger entries, 7 root-cause patterns each mapped to a policy reference, and 10 markdown policy documents indexed in SQLite FTS5.
- **Governed by construction:** 12 read-only tools carry `annotations.readOnlyHint: true`; exactly one write tool exists (`ops_file_dispute`) and it is itself guarded by SQLite triggers so it fails closed on closed, expired, missing, or repeated cases.
- **Grounded vs. ungrounded proof:** the repo ships a golden evaluation harness that runs the same Gemini model with and without the multi-agent tool stack. Live numbers are in [`docs/BLOG_POST.md`](docs/BLOG_POST.md) and `eval/results/latest.json`.

---

## The Closed Loop: One Gated Action, Atomic State Change

![Closed-loop gated action](docs/images/closed_loop_gated_action.png)

Ask the copilot **"File dispute for RCO-2026-0090 now"** (or click the fourth starter button) and watch:

- **BEFORE:** 18 open cases · $27,139.45 Recoverable Now · 98 ledger rows · $106,107.05 Recovery Secured
- **AFTER:** 17 open cases · $25,984.45 Recoverable Now · 99 ledger rows · $107,262.05 Recovery Secured

One `ops_file_dispute(case_id='RCO-2026-0090', actor_id='adk-gemini-copilot')` call. No raw SQL from the model, no guessing a case ID, no partial state. If the case is already filed, closed, or the deadline has passed, the tool returns `null` and writes nothing.

---

## Four Agents, Four Least-Privilege Toolsets

![Multi-agent and toolset flow](docs/images/multi_agent_mcp_flow.png)

| Agent | Toolset | Tools | Data source |
|---|---|---|---|
| `dwellguard_command_agent` (orchestrator) | — (routes via ADK `transfer_to_agent`) | — | — |
| `policy_guardian_agent` | `policy_guardian_toolset` | `policy_search`, `policy_lookup`, `wh_get_carrier_contract` | Policy Context Set (FTS5) + carrier contracts |
| `leakage_analyst_agent` | `leakage_analyst_toolset` | `wh_get_leakage_by_region`, `wh_get_carrier_scorecard`, `wh_get_issue_breakdown`, `wh_get_carrier_contract`, `wh_get_invoice_audit` | Leakage Warehouse (read-only SQLite) |
| `recovery_ops_agent` | `evidence_auditor_toolset` + `recovery_ops_action_toolset` | 5 read-only ops tools + **`ops_file_dispute`** | Recovery Ops Core (read-only + one gated action) |

**Guardrails:** all read tools are SELECT/WITH-only and annotated `readOnlyHint: true`; only `ops_file_dispute` has `readOnlyHint: false`; `recovery_ops_action_toolset` contains nothing else; the agent only files when the user names an explicit case ID, after confirming `AT_RISK` + `READY` evidence + unexpired deadline, and always reports refreshed KPIs and the new ledger row afterwards.

---

## Repository Structure

```text
dwellguard-command-center/
├── .agents/skills/dwellguard-recovery-lab/   # Guided lab Agent Skill (Stages 0–5 with gates) + troubleshooting
├── skills/byod-leakage-recovery-agent/       # Standalone reusable skill: bring your own dataset & build the same pattern
├── app/command_center.py                     # Google-colored Streamlit command center (KPIs, 3 tabs, copilot)
├── dwellguard_agent/
│   ├── __init__.py                           # Exports root_agent (also works with `adk web` / `adk run`)
│   ├── agent.py                              # 4-agent Google ADK hierarchy + instructions + toolset wiring
│   └── runtime.py                            # Persistent event-loop ADK bridge + live snapshot loader
├── toolbox/
│   ├── tools.template.yaml                   # 4 SQLite sources, 13 tools (12 read-only + 1 write), 4 toolsets
│   └── render_tools_yaml.py                  # Resolves data dir at startup; never writes secrets
├── data/
│   ├── generate_dwellguard_data.py           # Deterministic synthetic dataset generator
│   ├── dwellguard_wh.db                      # (generated · gitignored) invoice-audit warehouse
│   ├── dwellguard_ops.db                     # (generated · gitignored) recovery queue, ledger, guard triggers
│   ├── dwellguard_policy.db                  # (generated · gitignored) 10 policy docs + chunks + FTS5 index
│   ├── csv/                                  # (generated · gitignored) CSV exports of all 6 tables
│   ├── dataset_summary.json                  # Committed snapshot facts summary
│   └── eval_facts.json                       # Committed authoritative golden facts
├── policy/                                   # 10 governed D&D policy markdown documents (DMG-*)
├── okf_bundle/                               # OKF v0.2 context set: router, asset docs, concepts, policies
├── eval/
│   ├── golden_questions.jsonl                # 10 golden business questions with keyword-group rubrics
│   └── run_eval.py                           # --mode offline | live (grounded ADK team vs ungrounded Gemini)
├── docs/
│   ├── BLOG_POST.md                          # Publication-ready hands-on technical blog
│   ├── IMPLEMENTATION_GUIDE.md               # Step-by-step runbook (local, eval, Cloud Run, cleanup)
│   ├── render_diagrams.py                    # Reproducible Pillow renderer for the 3 diagrams
│   └── images/                               # Google-colored PNG diagrams
├── infra/
│   ├── 01_enable_apis_and_iam.sh             # Enable APIs + user IAM (--condition=None)
│   ├── 02_run_local.sh                       # Generate data, render config, run Toolbox + Streamlit on :8080
│   ├── 03_deploy_cloud_run.sh                # Build & deploy from source with least-privilege runtime SA
│   └── 99_cleanup.sh                         # Delete the Cloud Run service and runtime SA only
├── tests/validate_project.py                 # Zero-dependency validator (AST, YAML, dataset, shell, docs, secrets)
├── Dockerfile · entrypoint.sh                # Bundles the app + Toolbox binary; renders config, boots loopback Toolbox
├── requirements.txt · .env.example · AGENTS.md · LICENSE
```

---

## Quickstart

### Prerequisites

- Python 3.11+ (built and tested on Python 3.12)
- Google Cloud SDK (`gcloud`) authenticated with a project that has billing enabled
- Permission to enable APIs and use Gemini Enterprise Agent Platform (the `aiplatform.googleapis.com` API)
- Application Default Credentials: `gcloud auth application-default login`

### 1. Configure

```bash
git clone https://github.com/Shivaji-Suruguru/dwellguard-command-center.git
cd dwellguard-command-center
cp .env.example .env
# Edit .env: PROJECT_ID, GOOGLE_CLOUD_PROJECT (same value), GEMINI_MODEL=gemini-3.8-flash,
# and optionally PRINCIPAL_EMAIL to grant your user the deployment roles.
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

> **Note:** `GOOGLE_GENAI_USE_VERTEXAI=TRUE` is the environment variable name the `google-genai` SDK still reads for Gemini Enterprise Agent Platform authentication; it is kept for SDK compatibility only.

### 2. Enable APIs & IAM, then run locally

```bash
./infra/01_enable_apis_and_iam.sh     # Cloud Run, Cloud Build, Artifact Registry, aiplatform
./infra/02_run_local.sh               # downloads Toolbox v1.19.0, generates data, launches on :8080
```

Open `http://localhost:8080` (in Cloud Shell, use **Web Preview → port 8080**). `02_run_local.sh` generates the SQLite dataset only if it is missing, renders `toolbox/tools.yaml`, starts MCP Toolbox on `127.0.0.1:5000`, and launches Streamlit. To reset the demo to the pristine snapshot, delete `data/dwellguard_*.db` and rerun the script.

> **Generated data is gitignored.** `data/*.db`, `data/*.db-wal`, `data/*.db-shm`, and `data/csv/` are rebuilt deterministically by `data/generate_dwellguard_data.py --as-of 2026-12-25` (never hand-edited). Git tracks only the generator plus the small `dataset_summary.json` / `eval_facts.json` facts files. A fresh clone self-heals: `tests/validate_project.py` and `Dockerfile` both run the generator when the DBs are absent, and `02_run_local.sh` does the same locally.

**Windows / PowerShell equivalent** (the shell scripts target Cloud Shell / Linux / macOS):

```powershell
.\.venv\Scripts\python.exe data\generate_dwellguard_data.py --as-of 2026-12-25
.\.venv\Scripts\python.exe toolbox\render_tools_yaml.py
# Terminal 1 — MCP Toolbox on loopback only:
.\toolbox\toolbox.exe --config toolbox\tools.yaml --address 127.0.0.1 --port 5000 --disable-reload `
  --allowed-origins http://localhost:8501,http://127.0.0.1:8501 --allowed-hosts localhost,127.0.0.1
# Terminal 2 — the command center:
.\.venv\Scripts\python.exe -m streamlit run app\command_center.py --server.port 8501 --server.headless=true
```

(Download the official Toolbox binary for your platform from `https://storage.googleapis.com/mcp-toolbox-for-databases/v1.19.0/<os>/<arch>/toolbox` and save it as `toolbox/toolbox.exe` on Windows.)

### 3. Deploy to Cloud Run

```bash
./infra/03_deploy_cloud_run.sh
```

Creates a least-privilege runtime service account (`roles/aiplatform.user`, `roles/serviceusage.serviceUsageConsumer`, `roles/logging.logWriter`, each bound with `--condition=None`), builds from source with Cloud Build, and deploys the container. Because the SQLite DBs are gitignored, the Docker build regenerates the deterministic snapshot (`RUN python3 /app/data/generate_dwellguard_data.py --as-of 2026-12-25`) inside the image — a deploy from a clean clone needs no local data. Inside the container `entrypoint.sh` starts MCP Toolbox on `127.0.0.1:5000` and Streamlit on `$PORT` (8080). The synthetic demo dataset is public for easy review; for a real deployment swap `--allow-unauthenticated` for `--no-allow-unauthenticated` and grant `roles/run.invoker` explicitly. Tear down with `./infra/99_cleanup.sh`.

---

## Validation & Evaluation

```bash
python3 tests/validate_project.py          # zero-dependency, no network, no cloud spend
python3 eval/run_eval.py --mode offline    # golden set + rubrics sanity check
python3 eval/run_eval.py --mode live --model gemini-3.8-flash   # needs live Toolbox + ADC
```

- `tests/validate_project.py` runs 6 groups of checks: AST + renderer, Toolbox YAML schema and single-write isolation, dataset integrity (counts, sums, triggers, FTS5, CSVs, facts; on a fresh clone it first runs `data/generate_dwellguard_data.py --as-of 2026-12-25` because the DBs are gitignored), shell scripts + Dockerfile, docs/diagrams/skills/OKF/golden-set/branding, and a zero-secret scan with git hygiene checks.
- `eval/run_eval.py --mode live` compares the **grounded** 4-agent ADK team (tools only, no memorized numbers) against the **same model ungrounded** (no tools, no context) over 10 golden questions. Results are written to `eval/results/latest.json` (gitignored). Live results and analysis are published in [`docs/BLOG_POST.md`](docs/BLOG_POST.md).

---

## Deliverables Map (Skill Ville Challenge)

| Challenge deliverable | Where it lives in this repo |
|---|---|
| **1. Extended repository** (built on Project 5's ADK + MCP Toolbox multi-agent pattern) | This repository: 4-agent ADK hierarchy, 4 least-privilege toolsets, one gated write action with SQLite triggers, Google-colored Streamlit UI, Cloud Run deployment scripts, deterministic own dataset, OKF context bundle, evaluation harness, validator |
| **2. Agent Skill** | **Guided lab skill:** [`.agents/skills/dwellguard-recovery-lab/SKILL.md`](.agents/skills/dwellguard-recovery-lab/SKILL.md) (+ [`references/troubleshooting.md`](.agents/skills/dwellguard-recovery-lab/references/troubleshooting.md)) — walks a user through Stages 0–5 with Yes/No gates.<br>**Standalone reusable skill:** [`skills/byod-leakage-recovery-agent/SKILL.md`](skills/byod-leakage-recovery-agent/SKILL.md) — apply the pattern to your own dataset/domain, with a hard `CHECKPOINT` before any production write tool is created. |
| **3. Hands-on technical blog** | [`docs/BLOG_POST.md`](docs/BLOG_POST.md) — problem, domain primer, architecture, dataset design, deterministic generator, MCP Toolbox configuration, ADK multi-agent wiring, the gated closed loop, live evaluation results, Cloud Run deployment and takeaways. |
| **Implementation runbook** | [`docs/IMPLEMENTATION_GUIDE.md`](docs/IMPLEMENTATION_GUIDE.md) |

**Challenge page:** https://goo.gle/skill-ville-challenge · **Credits & rules:** https://codevipassana.dev

---

## Security, Privacy & Data Provenance

- **Zero secrets in the repo.** `.env` is gitignored; `.env.example` uses placeholders; the validator fails if secrets, real corporate emails, or local user paths appear in tracked files.
- **No real company data.** All carriers, ports, invoices, containers, rates, and cases are synthetic and generated deterministically by `data/generate_dwellguard_data.py`. Carrier names are fictional; any resemblance to real carriers is coincidental.
- **Least privilege.** 12 of 13 tools are read-only and SELECT-only; the single write tool is isolated on its own Toolbox source and toolset, and its own SQL + SQLite triggers enforce eligibility.
- **Human-in-the-loop by default.** The agent files a dispute only when the user explicitly names a case ID; otherwise it lists open cases and asks which one to file.

## License

Apache 2.0 — see [`LICENSE`](LICENSE). Pattern and series inspiration: Abirami Sukumaran's *Project 5: Multi-Agent Data App with Google ADK & MCP Toolbox on Cloud Run*.
