---
name: byod-leakage-recovery-agent
description: Standalone reusable skill for building a governed, multi-agent "leakage recovery" data app on your own dataset (invoice overcharges, claims leakage, refund abuse, freight demurrage & detention, vendor billing errors) with Google ADK, MCP Toolbox for Databases, and Gemini Enterprise Agent Platform. Guides schema-first tool design, least-privilege toolsets, one hard-gated write action, an evaluation harness, and deployment — with explicit human checkpoints before any production write tool.
---

# BYOD Leakage Recovery Agent — Build a Governed Multi-Agent Recovery Desk on Your Own Data

This skill makes the **DwellGuard Command Center** pattern reusable (a Skill Ville challenge submission, extending Project 5's ADK + MCP Toolbox Multi-Agent App). Use it when a business analyst, finance ops lead, or data engineer wants to turn **billing errors / leakage hiding in transactional data** into a governed workflow:

**Spot (KPIs & analytics) → Ask (policy-grounded multi-agent Q&A) → Act (one gated recovery action) → Refresh (live KPIs + immutable ledger).**

Typical domains: freight demurrage & detention, parcel/air freight late-fee overcharges, telecom/wireless billing errors, insurance claims leakage, SaaS subscription refund abuse, procurement contract-compliance overbilling, hospital/medical billing under-recovery.

Do **not** use this skill for generic chatbots, forecasting-only projects, or dashboards with no governed action. This pattern is specifically about **closing the loop from finding leakage to recovering it safely**.

---

## Core Design Principles (never violate)

1. **Grounded numbers only.** Every figure the agent says must come from a live MCP tool result. If a tool doesn't return it, the answer is "the data is not available", not an estimate.
2. **Policies are first-class data.** Governed policy documents live in their own read-only store with full-text search; root-cause codes always cite a policy reference.
3. **Schema-first, zero-improvised-SQL.** Agents never write SQL at runtime. Every tool is a predefined, parameterized, SELECT-only statement documented in a context bundle.
4. **Least privilege by construction.** Read-only tools are annotated `readOnlyHint: true` and grouped into agent-specific toolsets. Exactly **one** write tool may exist, isolated on its own source and toolset and given only to the Recovery Ops agent.
5. **The database enforces the guardrail, not the prompt.** The write tool's own SQL must include row-level eligibility predicates, and a DB trigger/constraint must independently reject invalid writes and apply side effects atomically.
6. **Human-in-the-loop for writes.** Never invoke the write tool unless the user explicitly named a specific record ID. If no ID is given, list eligible records and ask. Never invent IDs.
7. **Real snapshots, not vibes.** Pin a deterministic snapshot date (`as_of_date`), generate facts into an `eval_facts.json`, and write a validator that fails when numbers drift.

---

## Inputs to Collect First

Ask the user for (or infer from their repo/data):

- **Domain & goal:** what leakage is being recovered, what "recovered" means (credit, refund, dispute filed, cash collected).
- **Transaction data:** invoice/claim/order-level rows with billed amount, expected/compliant amount, issue/root-cause codes, and timestamps.
- **Contract/rate data:** rates, caps, thresholds, windows, exclusions per vendor/carrier/customer.
- **Policy corpus:** markdown/PDF/text rules, SOPs, filing procedures, KPI definitions (with stable policy refs like `POL-2026-01`).
- **KPI dictionary:** at least `Audit Scope`, `Identified Leakage`, `Leakage Rate`, `Open/Recoverable`, `Deadline Watch`, `Recovery Secured`.
- **Candidate single write action:** the smallest real-world action that advances one eligible record (file a dispute, issue a credit note, open a claim). Define its eligibility predicate and who is allowed to trigger it.
- **Data sensitivity:** PII in rows? Real customer names? Production systems? This determines dry-run vs real action and public vs authenticated hosting.

> **CHECKPOINT 1 — Scope confirmation (required before writing code).**
> Pause and present a 1-page plan to the user: domain, data sources, 4–7 KPIs with exact formulas, the one proposed write action and its eligibility predicate, actor ID convention, snapshot date, and what is synthetic vs real. Ask: *"Shall I build this as a local-first demo on synthetic data first, or wire it directly to your real data? (Demo first is strongly recommended.)"* Do not proceed until they confirm.

---

## Step 1 — Snapshot, Determinism & Ground Truth

- Prefer a **scripted generator** first (`data/generate_<project>_data.py`) that produces a **fully synthetic, deterministic** dataset (fixed seed) and computes every fact from the same rows it writes. This lets you test the entire stack with zero data-privacy or external-DB setup.
- If the user supplies real data, **do not copy raw sensitive rows into the repo or send them to the model**. Load them into the database out-of-band, store only aggregate-safe docs, and keep `.env`/credentials out of git.
- Pin `as_of_date` in a metadata table (`ops_meta`) and compute days-to-deadline with SQL date functions against it — never hard-code dates inside tools.
- Emit: `<wh>.db`, `<ops>.db`, `<policy>.db`, CSV exports, `dataset_summary.json`, and **`eval_facts.json`** (the ground truth for every KPI the agent will be asked about).
- Write the ground truth so the validator can assert it: row counts, sums, status counts, trigger names, FTS hits, first eligible record, top region/vendor/root cause.

**Storage choice:** SQLite + FTS5 + triggers is ideal for a portable demo and analyst laptop (MCP Toolbox `type: sqlite`). For production, swap the same schema onto PostgreSQL/BigQuery/AlloyDB and keep the tool contract identical (MCP Toolbox supports these source types). Document the swap; do not change the agent interface.

---

## Step 2 — Policy Corpus & Context Bundle (OKF-style)

- 8–12 concise markdown policies under `policy/` with front-matter (`policy_ref`, `title`, `doc_type`, `verified`). Cover: recovery charter + KPI definitions, each root-cause rule, filing deadline & escalation, waiver/exception policy.
- Chunk policies by `##` headings into `policy_chunks` (one row per section) and build an FTS5 index. Expose two tools: `policy_search(query)` (snippet + policy_ref, ranked) and `policy_lookup(policy_ref)` (all sections).
- Build a context bundle (`okf_bundle/`): `agents.md` (root router + critical guardrails), `assets.md`, and one doc per table (grain, key columns, enum translations, verified SQL, snapshot values), one per concept (KPI formulas), one per policy. This is what both humans and agents read before touching data.

---

## Step 3 — MCP Toolbox: Schema-First Tools & Least-Privilege Toolsets

Create `toolbox/tools.template.yaml` (multi-document YAML) + `toolbox/render_tools_yaml.py`. Use **separate sources** so privileges are isolated:

```yaml
kind: source
name: policy-source
type: sqlite
database: "{{DATA_DIR}}/policy.db"
---
kind: source
name: warehouse-source
type: sqlite
database: "{{DATA_DIR}}/wh.db"
---
kind: source
name: ops-readonly-source
type: sqlite
database: "{{DATA_DIR}}/ops.db"
---
kind: source
name: ops-action-source
type: sqlite
database: "{{DATA_DIR}}/ops.db"
```

Rules for every tool:

- `type: sqlite-sql` (or your engine's `-sql` type), `source:` one of the above.
- **Read-only tools:** `annotations: { readOnlyHint: true, idempotentHint: true }`; SQL statement starts with `SELECT` or `WITH`; every variable is a `?` parameter declared under `parameters`; aggregate-first outputs (KPIs, grouped breakdowns, top-N lists) unless a specific record is requested by ID.
- **The one write tool:** `annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: false }`; lives on `ops-action-source`; statement is a guarded `INSERT ... SELECT ... WHERE <eligibility> RETURNING ...`; record `actor_id`, `policy_ref`, timestamp; append to an append-only ledger.
- **Toolsets map 1-to-1 to agents.** Give each specialist only what it needs. Keep the write tool in its own single-tool toolset. If two agents share a read tool (e.g., contract terms), list it in both read toolsets — never in the action toolset.

Target shape: **3–5 read-only toolsets**, **10–15 tools total**, **1 write tool**. Example mapping from DwellGuard:

| Toolset | Example tools | Agent |
|---|---|---|
| `policy_guardian_toolset` | `policy_search`, `policy_lookup`, `wh_get_carrier_contract` | Policy & Contract Guide |
| `leakage_analyst_toolset` | `wh_get_leakage_by_region`, `wh_get_carrier_scorecard`, `wh_get_issue_breakdown`, `wh_get_invoice_audit`, shared contract lookup | Leakage Analyst |
| `evidence_auditor_toolset` | `ops_get_recovery_kpis`, `ops_list_open_cases`, `ops_get_case_details`, `ops_build_evidence_pack`, `ops_get_recovery_ledger` | Recovery Ops (read side) |
| `recovery_ops_action_toolset` | `ops_file_dispute` **only** | Recovery Ops (write side) |

**Database-enforced guardrails.** Add triggers (SQLite example):

```sql
CREATE TRIGGER trg_guard BEFORE INSERT ON recovery_actions
WHEN NOT EXISTS (
  SELECT 1 FROM recovery_cases
  WHERE case_id = NEW.case_id AND case_status = 'AT_RISK' AND evidence_status = 'READY'
    AND deadline_date >= (SELECT value FROM ops_meta WHERE key = 'as_of_date')
)
BEGIN SELECT RAISE(ABORT, 'case not eligible to file'); END;

CREATE TRIGGER trg_apply AFTER INSERT ON recovery_actions
BEGIN
  UPDATE recovery_cases SET case_status = 'FILED', filed_at = NEW.created_at
  WHERE case_id = NEW.case_id;
END;
```

Verify the write tool live before wiring agents: (1) an eligible record succeeds and returns the ledger row; (2) a repeat call returns `null` with no side effect; (3) a closed/expired/unknown record returns `null`; (4) KPIs reconcile (`Open -1`, `Recoverable -amount`, `Secured +amount`, `Ledger +1`). Reset the demo DB from the generator afterwards.

> **CHECKPOINT 2 — Before creating or enabling any production write tool.**
> If the user's data is real or the action commits real money, filings, or customer records, stop and present: the exact SQL, the eligibility predicate, which actor ID is recorded, whether the action is **dry-run** or live, who has authority to trigger it, and how to undo/reverse a mistaken filing. Require explicit written confirmation ("yes, create the live write tool") before proceeding. If the user is unsure, ship the read-only insights + a human-approval queue instead, or make the tool write to a `pending_approval` table only.

---

## Step 4 — Google ADK Multi-Agent Team

Build with `google-adk` + `toolbox-adk` (`ToolboxToolset(server_url=..., toolset_name=...)`). Hierarchy: 1 orchestrator (`LlmAgent`) + 3 specialists wired as `sub_agents`:

1. **Policy & Contracts Guide** — policy search/lookup + contract lookup. Must cite policy refs; translate internal codes; no write tools.
2. **Leakage Analyst** — warehouse analytics tools. Lead with the biggest finding, then supporting dollar/count/percent numbers; cite the governing policy for each root cause; no write tools.
3. **Recovery Ops** — read-only queue/evidence/KPI/ledger tools **plus** the one write tool. Instructions must enforce: inspect before filing; call the write tool only when the user names an explicit record ID; if no ID, list open records and ask which one; after a successful write, immediately re-read KPIs and the ledger and report the delta; if the tool returns nothing, state that nothing changed.
4. **Orchestrator** — delegates by topic and synthesizes; never fabricates numbers or claims an action succeeded without tool confirmation.

Instruction pattern that works well:

- "Always call `<tools>` before answering. Never invent, estimate, or recall figures."
- "Translate codes: `<CODE>` → plain English."
- "ONLY invoke `<write_tool>` when the user has explicitly asked to <action> a specific `<id>` (e.g., '... <ID>'). Never invent an ID."
- "Before <action>, call `<check tools>` to confirm `<eligibility fields>`. If not eligible, do NOT call the action; explain what is missing."
- "After the action, call `<KPI tool>` and `<ledger tool>`; if the action returns no row/null, say it could not be completed and report status."

Runtime bridge (`runtime.py`): run ADK's async `Runner` on one long-lived background event loop (so Streamlit reruns don't close it), create a session per chat, and walk events collecting: authors (agents invoked), `get_function_calls()` (tool names/args, mark write tools), and final response text. Also provide a simple read-only snapshot loader for dashboard cards using `ToolboxSyncClient` directly. Map each tool name to the control-plane layer it activates so the UI can show which layer answered.

> **CHECKPOINT 3 — Agent review.** Before the demo: print the full tool inventory per agent, the write-tool instruction block, and the negative-test plan ("file without an ID", "repeat filing", "file a closed record"). Get the user's OK, or adjust instructions/toolsets first.

---

## Step 5 — Close the Loop in the UI (optional but high impact)

A single-tab Streamlit app is enough:

- 4 plain-English KPI cards, each tagged with the data layer behind it.
- Three tabs: **Live Queue** (chart + filterable table with humanized codes and days-left/priority), **Leakage Analytics** (grouped charts, vendor scorecard, root-cause breakdown with policy refs), **Ledger** (latest immutable entries).
- Copilot pane: 4 one-click starter prompts (policy rules, leakage concentration, records needing action, "File <action> for <first eligible ID>"). Render assistant message badges for agents invoked and an expander listing every tool call as *Read-only* or *Verified Action*.
- Listen for a write-tool call in the agent result; if detected, refresh the snapshot and show a banner with the exact KPI delta and the record ID (or a warning banner when no state changed). Let the database be the source of truth — never compute KPI deltas client-side except to display what refreshed from the DB.

---

## Step 6 — Grounding Evaluation Harness (the proof)

- Write **10–15 golden questions** in JSONL covering every agent/topic: policy rules (with contract specifics), regional/vendor/root-cause leakage, KPI definitions, open counts and deadline windows, one-record detail, evidence list, audit scope. Each item has `id`, `topic`, `question`, `required_groups` (list of regex-alternative lists; every group must match at least once), and `notes`.
- `eval/run_eval.py --mode offline` validates the set and rubric sanity (empty answer fails every group) without network or third-party packages.
- `--mode live` runs each question through the **grounded** ADK multi-agent bridge (fresh session per question) and through an **ungrounded** model call with the same model, temperature 0, no tools, system prompt: "Answer concisely from your own knowledge; if you do not know exact figures, give your best estimate." Grade both with the same rubrics; print per-question PASS/FAIL and accuracy; save a JSON report (`eval/results/latest.json`, gitignored).
- Report real numbers, including failures and rubric weaknesses, in the blog/README. Expect grounded ≈ 90–100% and ungrounded near 0–20% on private-data questions.

> **CHECKPOINT 4 — Publish the evidence.** Share the live report path and headline numbers with the user before writing docs/README claims. If grounded accuracy is low, fix instructions/toolsets first (don't loosen rubrics silently — document any rubric change and rerun).

---

## Step 7 — Validator & Zero-Secret Hygiene

Write `tests/validate_project.py` using only the stdlib. Must cover:

1. AST-parse all Python modules; render the Toolbox template to a temp file and assert no unresolved placeholders.
2. If PyYAML is available, parse the template: expected sources, 12 read tools with `readOnlyHint: true` and no write keywords, exactly one write tool on the action source with eligibility predicates + RETURNING, toolsets cover all tools, action toolset contains only the write tool. Fallback to token checks if PyYAML is missing.
3. Open SQLite DBs read-only and assert every snapshot fact: counts, sums, top region/vendor/issue, status counts, over-threshold rows == cases, open & critical case sums, ledger rows/sum == closed-case sum, first eligible record, triggers exist, FTS search returns hits, CSVs exist and are non-empty, `eval_facts.json` matches.
4. Shell scripts: `#!/usr/bin/env bash`, `set -euo pipefail`, `--condition=None` on every IAM binding, `bash -n` when a real POSIX bash is available (probe with `bash -c "exit 0"`; skip on Windows WSL stubs with a structural fallback). Dockerfile/entrypoint checks (Toolbox binary download, loopback `127.0.0.1:5000`, renders template, `COPY data`).
5. Required docs/diagrams/skills/OKF files exist; branding says "Gemini Enterprise Agent Platform" and does not contain retired brand names; golden set valid JSONL with compilable regexes.
6. Zero-secret scan across repo (skip `.git`, `.venv`, `__pycache__`, `.env`, `tools.yaml`, binaries, DBs, PNGs, logs, `eval/results`) for API keys (`AIza…`), private key blocks, GitHub tokens, OAuth tokens, corporate emails, local user paths; plus git hygiene (no `.env`, DBs, `tools.yaml`, binaries, eval results tracked; `.env` ignored).

Also write `AGENTS.md` with project rules (naming, schema-first, least privilege, zero secrets, dataset reset, validation) and `troubleshooting.md` from real failures you hit.

---

## Step 8 — Deploy (Cloud Run pattern)

- `Dockerfile`: `python:3.12-slim`; download the official MCP Toolbox binary for `linux/amd64` at build; install requirements; copy `app`, agent package, `toolbox/`, `data/` (SQLite DBs), `policy/`, and `entrypoint.sh`.
- `entrypoint.sh`: render template to `/tmp/tools.yaml`; start Toolbox on `127.0.0.1:5000` in the background; wait via TCP probe; `exec streamlit run ... --server.port="$PORT" --server.address=0.0.0.0 --server.headless=true`.
- `infra/03_deploy_cloud_run.sh`: create a least-privilege runtime service account (`roles/aiplatform.user`, `roles/serviceusage.serviceUsageConsumer`, `roles/logging.logWriter`, each with `--condition=None`); `gcloud run deploy --source .` with env vars (`GOOGLE_GENAI_USE_VERTEXAI=TRUE`, `GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION=global`, `GEMINI_MODEL`, `TOOLBOX_URL=http://127.0.0.1:5000`, data dir). Keep demo public only if data is synthetic; otherwise require auth (`--no-allow-unauthenticated` + `roles/run.invoker`).
- **Production caveat:** SQLite inside a Cloud Run instance is per-instance and ephemeral. For real multi-user writes, point the Ops sources at a shared durable database (AlloyDB/Cloud SQL/Spanner) and keep the same tool contract and guard triggers.
- `infra/99_cleanup.sh`: delete the service and runtime SA; document billing implications.

---

## Step 9 — Deliverables & Submission Packaging (Skill Ville style)

1. **Extended repo** with README (problem, snapshot table, architecture image, quickstart, deliverables map, security), AGENTS.md, validator, troubleshooting, env example, diagrams (reproducible render script).
2. **Agent Skill(s):** a guided lab skill (`.agents/skills/<name>/SKILL.md` + `references/troubleshooting.md`, Stages 0–5, explicit gates, official naming) and optionally a standalone BYOD skill (like this one) in `skills/`.
3. **Hands-on tech blog** (`docs/BLOG_POST.md`): hook/problem, domain primer, why this base project + what changed, architecture, dataset design and generator, MCP Toolbox config + least-privilege tables, multi-agent wiring + guardrails, closed-loop walkthrough with real deltas, evaluation methodology + **real results**, deployment, reproduce steps, limitations/next steps, links.
4. Never include secrets, real project IDs, real user paths, or real customer data.

---

## Anti-Pattern Checklist (fail the build if any is true)

- [ ] More than one write-capable tool, or a read toolset containing the write tool.
- [ ] Read-only tool missing `readOnlyHint: true` or containing DML/DDL keywords.
- [ ] Write tool without row-level eligibility predicates in its SQL, or without a DB guard trigger/constraint and audit ledger.
- [ ] Agent allowed to invent record IDs or to write without explicit user naming of the record.
- [ ] Agent reciting numbers without calling a tool, or UI computing KPI numbers without reading the DB.
- [ ] Hard-coded snapshot date inside tool SQL instead of reading `ops_meta`.
- [ ] Golden-set rubrics loosened after seeing results without documenting it.
- [ ] `.env`, rendered `tools.yaml`, binaries, DBs with real data, or eval results committed to git.
- [ ] Docs using retired brand names instead of **Gemini Enterprise Agent Platform**.

---

## Reusable Prompt Skeleton (copy into a new repo)

> Build a governed leakage-recovery command center for **<domain>** using Google ADK + MCP Toolbox on SQLite, following the DwellGuard pattern. Data: <tables/fields>. Policies: <rules>. KPIs: <list with formulas>. One gated write action: **<action(record_id, actor_id)>** that is allowed only when `<eligibility predicate>`, appends to an immutable ledger, and flips the record status in the same transaction via DB triggers. Build: deterministic synthetic generator → SQLite (+FTS5 for policies) → `tools.template.yaml` with 4 sources, 12 read-only tools (`readOnlyHint: true`), 1 write tool, 4 toolsets → 4-agent ADK hierarchy with grounding/gating instructions → Streamlit one-tab UI → golden-set grounded-vs-ungrounded eval → validator → Cloud Run scripts → README + AGENTS.md + guided SKILL.md + standalone skill + blog. Stop at CHECKPOINT 1 (scope) and CHECKPOINT 2 (before any production write tool) for my approval.
