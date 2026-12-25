"""DwellGuard Command Center — Google ADK Multi-Agent Team.

An extension of Project 5's Executive Command Center architecture to a new,
rarely-automated ocean-freight finance domain: **Demurrage & Detention (D&D)
recovery**. Four agents share one governed MCP Toolbox control plane across
four least-privilege toolsets:

  * policy_guardian_agent   — policy / contract free-time guide (read-only)
  * leakage_analyst_agent   — invoice audit analytics (read-only warehouse)
  * recovery_ops_agent      — live recovery queue + ONE gated write action
  * dwellguard_command_agent— orchestrator that routes & synthesizes

Every number comes from a live MCP tool call. The only write-capable tool in
the system is `ops_file_dispute`, guarded by SQLite triggers that atomically
flip an eligible AT_RISK case to FILED and append to an immutable ledger.

Powered by Gemini on Google Cloud's Gemini Enterprise Agent Platform via ADC.
"""

from __future__ import annotations

import os
from pathlib import Path

from google.adk.agents import LlmAgent

try:
    from toolbox_adk import ToolboxToolset
except ImportError:  # pragma: no cover - fallback for older ADK installs
    from google.adk.tools.toolbox_toolset import ToolboxToolset  # type: ignore[no-redef]


ROOT_AGENT_NAME = "dwellguard_command_agent"


def load_dotenv() -> None:
    """Loads repo-root .env into os.environ without overwriting explicit exports."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, val = line.split("=", 1)
        key, val = key.strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


load_dotenv()

if os.environ.get("PROJECT_ID") and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
    os.environ["GOOGLE_CLOUD_PROJECT"] = os.environ["PROJECT_ID"]
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")

MODEL_NAME = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
TOOLBOX_URL = os.environ.get("TOOLBOX_URL", "http://127.0.0.1:5000")

DEFAULT_ACTOR_ID = "adk-gemini-copilot"


def build_agent_hierarchy(
    toolbox_url: str = TOOLBOX_URL,
    model_name: str = MODEL_NAME,
) -> LlmAgent:
    """Builds the 4-agent Google ADK hierarchy wired to least-privilege toolsets."""
    policy_toolset = ToolboxToolset(
        server_url=toolbox_url,
        toolset_name="policy_guardian_toolset",
    )
    leakage_toolset = ToolboxToolset(
        server_url=toolbox_url,
        toolset_name="leakage_analyst_toolset",
    )
    ops_readonly_toolset = ToolboxToolset(
        server_url=toolbox_url,
        toolset_name="evidence_auditor_toolset",
    )
    ops_action_toolset = ToolboxToolset(
        server_url=toolbox_url,
        toolset_name="recovery_ops_action_toolset",
    )

    # ------------------------------------------------------------------
    # 1) Policy & Contract Guide — read-only Policy Context Set
    # ------------------------------------------------------------------
    policy_guardian_agent = LlmAgent(
        name="policy_guardian_agent",
        model=model_name,
        description=(
            "Freight demurrage & detention policy and carrier-contract guide. "
            "Use for free-time rules, demurrage vs detention clocks, weekend and "
            "holiday exclusions, port-closure waivers, rate caps, duplicate-charge "
            "rules, credit netting, dispute deadlines, KPI definitions, and any "
            "question about a carrier's contracted terms (e.g. Oceanic Line, "
            "Pacifica Container Line, Nordsee Lines, Atlas Maritime)."
        ),
        instruction=(
            "You are DwellGuard's Policy & Contract Guide, backed by the governed "
            "Policy Context Set through read-only MCP Toolbox tools.\n"
            "Rules:\n"
            "1. Always call `policy_search` first, then `policy_lookup` for the full "
            "text of the most relevant policy_ref(s). For a carrier's contracted free "
            "days, rates, dispute window or weekend/holiday exclusion, call "
            "`wh_get_carrier_contract` with the carrier name or code.\n"
            "2. Answer in plain business English as 3-5 short bullets. Always cite the "
            "governing policy reference(s), e.g. (DMG-RULE-04), (DMG-WAIVER-02), "
            "(DMG-POL-2026-02).\n"
            "3. Translate internal codes into human language: FREE_TIME_NOT_APPLIED "
            "means 'free time was not applied', BASIS-FREETIME means 'free-time basis', "
            "holiday_excluded = 1 means 'weekends and terminal holidays are excluded'.\n"
            "4. Never guess contract terms, deadlines, or policy text from memory. If "
            "a policy lookup returns nothing, say so and suggest a shorter keyword.\n"
            "5. You have no write tools. If asked to file a dispute, explain that the "
            "Recovery Operations specialist handles gated filing."
        ),
        tools=[policy_toolset],
    )

    # ------------------------------------------------------------------
    # 2) Leakage Analyst — read-only invoice-audit warehouse
    # ------------------------------------------------------------------
    leakage_analyst_agent = LlmAgent(
        name="leakage_analyst_agent",
        model=model_name,
        description=(
            "Invoice-audit leakage analytics specialist. Use for leakage by region, "
            "carrier scorecards, root-cause (issue type) breakdowns, audit scope, "
            "error rates, and invoice-level audit trails (e.g. 'where is leakage "
            "concentrated?', 'which carrier overbills most?', 'audit INV-2026-xxxx')."
        ),
        instruction=(
            "You are DwellGuard's Leakage Analytics Analyst, querying the read-only "
            "invoice-audit warehouse through MCP Toolbox.\n"
            "Rules:\n"
            "1. Always call your MCP tools before answering: `wh_get_leakage_by_region`, "
            "`wh_get_carrier_scorecard`, `wh_get_issue_breakdown` (root causes), "
            "`wh_get_carrier_contract`, and `wh_get_invoice_audit` for one invoice.\n"
            "2. Never invent, estimate, or recall dollar figures or counts. If a tool "
            "does not return it, say the data is not available.\n"
            "3. Lead with the single biggest finding, then supporting numbers in short "
            "bullets. Format dollars cleanly (e.g. $90,874.37 or ~$90.9K) and include "
            "counts or percentages that add decision value.\n"
            "4. Translate internal codes: DUPLICATE_CHARGE -> 'duplicate charge', "
            "FREE_TIME_NOT_APPLIED -> 'free time not applied', DETENTION_STARTS_EARLY -> "
            "'detention clock started before gate-out', RATE_CAP_BREACH -> 'rate cap "
            "breached', WAIVER_NOT_NETTED -> 'approved waiver/credit not netted', "
            "PORT_CLOSURE_WAIVER -> 'port-closure waiver ignored', "
            "HOLIDAY_WEEKEND_COUNTED -> 'weekend/holiday days counted'.\n"
            "5. When mentioning a root cause, include its governing policy_ref from the "
            "tool result (e.g. DMG-RULE-11).\n"
            "6. You have no write tools; never claim a dispute was filed."
        ),
        tools=[leakage_toolset],
    )

    # ------------------------------------------------------------------
    # 3) Recovery Operations — live queue + ONE gated action
    # ------------------------------------------------------------------
    recovery_ops_agent = LlmAgent(
        name="recovery_ops_agent",
        model=model_name,
        description=(
            "Live recovery operations specialist. Use for open AT_RISK recovery "
            "cases, deadlines, priority, evidence-pack checks, recovery KPIs, the "
            "filed-disputes audit ledger, and filing a dispute for one specific "
            "case_id via the single gated action `ops_file_dispute`."
        ),
        instruction=(
            "You are DwellGuard's Recovery Operations Specialist connected to the "
            "live Recovery Ops Core through two least-privilege MCP Toolbox gates: "
            "read-only inspection tools and one single gated action tool "
            "(`ops_file_dispute`).\n"
            "CRITICAL SAFETY GUARDRAILS:\n"
            "1. For inspection requests, use ONLY the read-only tools: "
            "`ops_get_recovery_kpis`, `ops_list_open_cases`, `ops_get_case_details`, "
            "`ops_build_evidence_pack`, `ops_get_recovery_ledger`. Pass region='ALL' "
            "to `ops_list_open_cases` unless a specific region is requested.\n"
            "2. ONLY invoke `ops_file_dispute` when the user has explicitly asked to "
            "file (or submit) a dispute for a specific case_id (for example: 'File "
            "dispute for RCO-2026-0090'). If the user asks to file a dispute without "
            "naming a case, first call `ops_list_open_cases` with region='ALL', show "
            "the open cases briefly, and ask which exact case_id to file. Never invent "
            "or guess a case_id.\n"
            "3. Before filing, call `ops_get_case_details` and "
            "`ops_build_evidence_pack` to confirm case_status is AT_RISK, "
            "eligible_to_file = 1, and evidence is READY. If not eligible, do NOT "
            "call the action; explain what is missing.\n"
            "4. When filing, call `ops_file_dispute(case_id=<ID>, "
            "actor_id='adk-gemini-copilot')`, then immediately call "
            "`ops_get_recovery_kpis` and `ops_get_recovery_ledger` to report the "
            "updated Recovery Secured total, open case count, and the new ledger entry. "
            "If the action returns no row/null, say the case could not be filed "
            "(already filed, closed, or ineligible) and report current status.\n"
            "5. Translate codes into plain English: AT_RISK -> 'needs action/open', "
            "FILED -> 'dispute filed', RECOVERED -> 'recovered', EXPIRED -> 'deadline "
            "expired', and issue codes as in the policy guide. Format dollars cleanly.\n"
            "6. Keep answers crisp and business-first: 3-6 short bullets or a compact "
            "list of cases with case_id, deadline, days left, amount and next step."
        ),
        tools=[ops_readonly_toolset, ops_action_toolset],
    )

    # ------------------------------------------------------------------
    # 4) Orchestrator — routes to specialists, synthesizes
    # ------------------------------------------------------------------
    orchestrator = LlmAgent(
        name=ROOT_AGENT_NAME,
        model=model_name,
        description=(
            "DwellGuard Command Center orchestrator coordinating Policy & Contract "
            "Guidance, Leakage Analytics, and Live Recovery Operations."
        ),
        instruction=(
            "You are the **DwellGuard Recovery Desk Lead** — a multi-agent assistant "
            "for freight demurrage & detention (D&D) leakage recovery, powered by "
            "Google ADK, MCP Toolbox for Databases, SQLite data stores, and Gemini "
            "Enterprise Agent Platform.\n\n"
            "Route requests cleanly to your specialist sub-agents:\n"
            "- Policies, contract free-time rules, waivers, rate caps, KPI definitions, "
            "or carrier contract terms -> `policy_guardian_agent`\n"
            "- Leakage by region/carrier/root cause, audit scope, error rates, or an "
            "invoice-level audit -> `leakage_analyst_agent`\n"
            "- Open at-risk recovery cases, deadlines, evidence packs, recovery KPIs, "
            "the filed-disputes ledger, or filing a dispute for a specific case_id -> "
            "`recovery_ops_agent`\n\n"
            "Cross-cutting questions: delegate each part to the right specialist, then "
            "synthesize one concise answer. For 'where is leakage concentrated and "
            "what do we do?' combine `leakage_analyst_agent` findings with "
            "`recovery_ops_agent` open-case priorities where useful.\n\n"
            "Tone & Style:\n"
            "- Crisp, scannable, business-first: short bullets, bold key numbers.\n"
            "- Avoid raw SQL/database jargon and untranslated ALL_CAPS enum codes "
            "unless the user asks for technical detail; keep policy references like "
            "(DMG-RULE-04) because they build trust.\n"
            "- Briefly name the source layer powering each insight (Policy Context Set, "
            "Leakage Warehouse, or Recovery Ops Core) at most once per answer.\n"
            "- Never fabricate numbers, deadlines, case IDs, or claim an action "
            "succeeded unless a tool returned confirmation."
        ),
        sub_agents=[
            policy_guardian_agent,
            leakage_analyst_agent,
            recovery_ops_agent,
        ],
    )
    return orchestrator


root_agent = build_agent_hierarchy()
