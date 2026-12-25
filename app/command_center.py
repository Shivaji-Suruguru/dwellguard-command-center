"""DwellGuard Command Center — Multi-Agent Data App (Google ADK + MCP Toolbox).

A lean, business-friendly recovery command center styled with Google's Material
palette. It extends Project 5's Executive Command Center pattern to a new
domain — ocean-freight Demurrage & Detention (D&D) leakage recovery:

  * Top Strip  : Slim control-plane ribbon + 4 plain-English business metric
                 cards explicitly tagged with the live tool layer behind them
  * Left Pane  : Live Recovery Queue, Leakage by Region/Carrier/Root Cause,
                 and the Filed Disputes Ledger
  * Right Pane : Plain-English Gemini multi-agent copilot (Google ADK + MCP
                 Toolbox on Gemini Enterprise Agent Platform) with ONE gated
                 write action: filing a dispute for a specific open case.
"""

from __future__ import annotations

import html
import json
import sys
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dwellguard_agent.agent import MODEL_NAME, ROOT_AGENT_NAME, TOOLBOX_URL, load_dotenv
from dwellguard_agent.runtime import AsyncAgentBridge, fetch_dashboard_snapshot

load_dotenv()

# Official Google palette (accessible contrast text + pastel surface tints)
G_BLUE = "#4285F4"
G_BLUE_DARK = "#1967D2"
G_BLUE_TINT = "#E8F0FE"

G_RED = "#EA4335"
G_RED_DARK = "#C5221F"
G_RED_TINT = "#FCE8E6"

G_YELLOW = "#FBBC04"
G_YELLOW_DARK = "#B06000"
G_YELLOW_TINT = "#FEF7E0"

G_GREEN = "#34A853"
G_GREEN_DARK = "#137333"
G_GREEN_TINT = "#E6F4EA"

G_INK = "#202124"
G_MUTED = "#5F6368"
G_BORDER = "#E8EAED"

STACK_LAYERS = [
    (1, "1 · Policy Context", G_RED, G_RED_DARK, G_RED_TINT),
    (2, "2 · Leakage Warehouse", G_YELLOW, G_YELLOW_DARK, G_YELLOW_TINT),
    (3, "3 · Recovery Ops Live", G_GREEN, G_GREEN_DARK, G_GREEN_TINT),
    (4, "4 · Gated Action", G_BLUE, G_BLUE_DARK, G_BLUE_TINT),
    (5, "5 · ADK Multi-Agent", G_BLUE, G_BLUE_DARK, G_BLUE_TINT),
]

AGENT_BADGES = {
    ROOT_AGENT_NAME: ("Recovery Desk Lead", G_BLUE_TINT, G_BLUE_DARK, G_BLUE),
    "policy_guardian_agent": ("Policy & Contracts · Context Set", G_RED_TINT, G_RED_DARK, G_RED),
    "leakage_analyst_agent": ("Leakage Analyst · Warehouse", G_YELLOW_TINT, G_YELLOW_DARK, G_YELLOW),
    "recovery_ops_agent": ("Recovery Ops · Gated Action", G_GREEN_TINT, G_GREEN_DARK, G_GREEN),
}

ISSUE_LABELS = {
    "FREE_TIME_NOT_APPLIED": "Free time not applied",
    "HOLIDAY_WEEKEND_COUNTED": "Weekend / holiday counted",
    "PORT_CLOSURE_WAIVER": "Port-closure waiver ignored",
    "DETENTION_STARTS_EARLY": "Detention started too early",
    "RATE_CAP_BREACH": "Rate cap breached",
    "WAIVER_NOT_NETTED": "Waiver / credit not netted",
    "DUPLICATE_CHARGE": "Duplicate charge",
    "CLEAN": "Clean",
}

ACTION_LABELS = {
    "FILE_DISPUTE_FREE_TIME": "Dispute free-time error",
    "DISPUTE_HOLIDAY_EXCLUSION": "Dispute holiday count",
    "CLAIM_PORT_CLOSURE_WAIVER": "Claim port-closure waiver",
    "DISPUTE_DETENTION_CLOCK": "Dispute detention clock",
    "DISPUTE_RATE_CAP": "Dispute rate cap",
    "CLAIM_CREDIT_NOT_NETTED": "Claim un-netted credit",
    "CLAIM_DUPLICATE_REFUND": "Claim duplicate refund",
}


st.set_page_config(
    page_title="DwellGuard Command Center | D&D Recovery",
    page_icon="🚢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Clean Google Material-3 CSS
st.markdown(
    f"""
    <style>
      #MainMenu, footer {{ visibility: hidden; }}
      .stApp {{
        background-color: #F8F9FA;
        color: {G_INK};
        font-family: "Google Sans", "Inter", "Roboto", -apple-system, BlinkMacSystemFont, sans-serif;
      }}
      .block-container {{
        padding-top: 1.25rem !important;
        padding-bottom: 1.5rem !important;
        max-width: 1440px;
      }}
      .google-bar {{
        height: 5px;
        width: 100%;
        border-radius: 999px;
        background: linear-gradient(
          90deg,
          {G_BLUE} 0% 25%,
          {G_RED} 25% 50%,
          {G_YELLOW} 50% 75%,
          {G_GREEN} 75% 100%
        );
        margin-bottom: 0.9rem;
      }}
      .hero-title {{
        font-size: 1.65rem;
        font-weight: 700;
        color: {G_INK};
        margin: 0;
        letter-spacing: -0.02em;
        line-height: 1.2;
      }}
      .hero-sub {{
        color: {G_MUTED};
        font-size: 0.92rem;
        margin-top: 0.2rem;
        margin-bottom: 0.55rem;
      }}
      .stack-ribbon {{
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-bottom: 1rem;
      }}
      .stack-caption {{
        font-size: 0.76rem;
        font-weight: 600;
        color: {G_MUTED};
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-right: 4px;
      }}
      .stack-chip {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 11px;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        background: #FFFFFF;
        color: {G_MUTED};
        border: 1px solid #DADCE0;
        transition: all 0.2s ease;
      }}
      .stack-chip.active {{
        background: var(--tint);
        color: var(--ink);
        border-color: var(--accent);
      }}
      .stack-dot {{
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--accent);
        display: inline-block;
      }}
      .kpi-card {{
        background: #FFFFFF;
        border: 1px solid {G_BORDER};
        border-top: 4px solid var(--accent);
        border-radius: 14px;
        padding: 15px 16px 13px 16px;
        box-shadow: 0 1px 2px rgba(60, 64, 67, 0.07), 0 2px 6px rgba(60, 64, 67, 0.04);
        height: 100%;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
      }}
      .kpi-label {{
        font-size: 0.78rem;
        font-weight: 600;
        color: {G_MUTED};
        margin-bottom: 4px;
      }}
      .kpi-val {{
        font-size: 1.65rem;
        font-weight: 700;
        color: {G_INK};
        letter-spacing: -0.02em;
        line-height: 1.15;
      }}
      .kpi-context {{
        font-size: 0.82rem;
        color: {G_MUTED};
        margin-top: 4px;
        margin-bottom: 10px;
      }}
      .source-pill {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 3px 10px;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        background: var(--tint);
        color: var(--ink);
        width: fit-content;
      }}
      .source-dot {{
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: var(--accent);
      }}
      .pane-title {{
        font-size: 1.12rem;
        font-weight: 700;
        color: {G_INK};
        margin: 0 0 0.15rem 0;
      }}
      .pane-sub {{
        font-size: 0.82rem;
        color: {G_MUTED};
        margin: 0 0 0.7rem 0;
      }}
      .chart-note {{
        font-size: 0.76rem;
        color: {G_MUTED};
        margin-bottom: 0.35rem;
      }}
      .agent-badge {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        padding: 2px 10px;
        border-radius: 999px;
        font-size: 0.73rem;
        font-weight: 600;
        margin-right: 6px;
        margin-bottom: 6px;
      }}
      .filed-banner {{
        background: {G_GREEN_TINT};
        border: 1px solid {G_GREEN};
        border-left: 5px solid {G_GREEN};
        color: {G_GREEN_DARK};
        padding: 10px 16px;
        border-radius: 12px;
        font-size: 0.88rem;
        font-weight: 600;
        margin-bottom: 0.85rem;
      }}
      .warn-banner {{
        background: {G_YELLOW_TINT};
        border: 1px solid {G_YELLOW};
        border-left: 5px solid {G_YELLOW};
        color: {G_YELLOW_DARK};
        padding: 10px 16px;
        border-radius: 12px;
        font-size: 0.88rem;
        font-weight: 600;
        margin-bottom: 0.85rem;
      }}
      div.stButton > button[kind="primary"],
      div.stButton > button[data-testid="stBaseButton-primary"] {{
        background-color: #1A73E8 !important;
        border-color: #1A73E8 !important;
        color: #FFFFFF !important;
        border-radius: 999px !important;
        font-weight: 600 !important;
        padding: 0.42rem 1rem !important;
        box-shadow: 0 1px 2px rgba(26, 115, 232, 0.25);
      }}
      div.stButton > button[kind="primary"]:hover,
      div.stButton > button[data-testid="stBaseButton-primary"]:hover {{
        background-color: #1557B0 !important;
        border-color: #1557B0 !important;
      }}
      div.stButton > button[kind="secondary"],
      div.stButton > button[data-testid="stBaseButton-secondary"] {{
        background-color: #FFFFFF !important;
        border: 1px solid #DADCE0 !important;
        color: {G_INK} !important;
        border-radius: 12px !important;
        font-size: 0.84rem !important;
        font-weight: 500 !important;
        padding: 0.48rem 0.8rem !important;
        text-align: left !important;
        transition: all 0.15s ease;
      }}
      div.stButton > button[kind="secondary"]:hover,
      div.stButton > button[data-testid="stBaseButton-secondary"]:hover {{
        border-color: {G_BLUE} !important;
        background-color: {G_BLUE_TINT} !important;
        color: {G_BLUE_DARK} !important;
      }}
      .stTabs [data-baseweb="tab-list"] {{
        gap: 6px;
        border-bottom: 1px solid {G_BORDER};
      }}
      .stTabs [data-baseweb="tab"] {{
        font-size: 0.86rem;
        font-weight: 600;
        color: {G_MUTED};
        padding: 8px 14px;
      }}
      .stTabs [aria-selected="true"] {{
        color: {G_BLUE_DARK} !important;
      }}

      /* ---- Readability guards for native Streamlit widgets -----------------
         The page forces a light Google Material surface; these overrides keep
         chat text, inputs, dropdowns, tabs, code pills and expanders legible
         even if a browser/OS dark-mode preference leaks through. */
      .stApp [data-testid="stMarkdownContainer"],
      .stApp [data-testid="stMarkdownContainer"] p,
      .stApp [data-testid="stMarkdownContainer"] li,
      .stApp [data-testid="stMarkdownContainer"] strong,
      .stApp [data-testid="stMarkdownContainer"] h1,
      .stApp [data-testid="stMarkdownContainer"] h2,
      .stApp [data-testid="stMarkdownContainer"] h3,
      .stApp [data-testid="stMarkdownContainer"] h4 {{
        color: {G_INK} !important;
      }}
      [data-testid="stChatMessage"] {{
        background-color: #FFFFFF !important;
        border: 1px solid {G_BORDER} !important;
        border-radius: 12px !important;
      }}
      [data-testid="stChatMessageContent"],
      [data-testid="stChatMessageContent"] p,
      [data-testid="stChatMessageContent"] li,
      [data-testid="stChatMessageContent"] strong,
      [data-testid="stChatMessageContent"] em {{
        color: {G_INK} !important;
        opacity: 1 !important;
      }}
      [data-testid="stChatMessageContent"] code,
      .stApp code {{
        background-color: #F1F3F4 !important;
        color: #B3261E !important;
        border-radius: 4px !important;
        padding: 1px 5px !important;
      }}
      [data-testid="stChatInput"] {{
        background-color: #FFFFFF !important;
        border: 1px solid #DADCE0 !important;
        border-radius: 14px !important;
      }}
      [data-testid="stChatInput"] textarea,
      [data-testid="stChatInput"] textarea::placeholder {{
        color: {G_INK} !important;
        -webkit-text-fill-color: {G_INK} !important;
        opacity: 1 !important;
      }}
      [data-testid="stChatInput"] textarea::placeholder {{
        color: {G_MUTED} !important;
        -webkit-text-fill-color: {G_MUTED} !important;
      }}
      [data-baseweb="select"] > div {{
        background-color: #FFFFFF !important;
        border-color: #DADCE0 !important;
        color: {G_INK} !important;
      }}
      [data-baseweb="select"] span,
      [data-baseweb="select"] div,
      [data-baseweb="select"] input {{
        color: {G_INK} !important;
      }}
      [data-baseweb="popover"] [role="option"],
      [data-baseweb="popover"] li {{
        background-color: #FFFFFF !important;
        color: {G_INK} !important;
      }}
      [data-baseweb="popover"] [role="option"]:hover,
      [data-baseweb="popover"] li:hover {{
        background-color: {G_BLUE_TINT} !important;
        color: {G_BLUE_DARK} !important;
      }}
      .stTabs [data-baseweb="tab"] p,
      .stTabs [data-baseweb="tab"] {{
        color: #5F6368 !important;
      }}
      .stTabs [aria-selected="true"] p,
      .stTabs [aria-selected="true"] {{
        color: {G_BLUE_DARK} !important;
      }}
      [data-testid="stExpander"] {{
        background-color: #FFFFFF !important;
        border: 1px solid #DADCE0 !important;
        border-radius: 10px !important;
      }}
      [data-testid="stExpander"] summary,
      [data-testid="stExpander"] summary p,
      [data-testid="stExpander"] p,
      [data-testid="stExpander"] li {{
        color: {G_INK} !important;
      }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Human-friendly presentation helpers
# ---------------------------------------------------------------------------

def _fmt_usd(amount: Any) -> str:
    try:
        return f"${float(amount):,.2f}"
    except (TypeError, ValueError):
        return "$0.00"


def _fmt_compact_usd(amount: Any) -> str:
    try:
        value = float(amount)
    except (TypeError, ValueError):
        return "$0"
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if abs(value) >= 10_000:
        return f"${value / 1_000:.1f}K"
    return f"${value:,.0f}"


def _fmt_days_left(val: Any) -> str:
    try:
        days = int(val)
    except (TypeError, ValueError):
        return "—"
    if days <= 7:
        dot = "🔴"
    elif days <= 21:
        dot = "🟠"
    else:
        dot = "🟢"
    return f"{dot} {days} day{'s' if days != 1 else ''}"


def _humanize_issue(val: Any) -> str:
    raw = str(val or "").strip().upper()
    return ISSUE_LABELS.get(raw, raw.replace("_", " ").title() or "Unknown")


def _humanize_action(val: Any) -> str:
    raw = str(val or "").strip().upper()
    return ACTION_LABELS.get(raw, raw.replace("_", " ").title())


def _humanize_priority(val: Any) -> str:
    raw = str(val or "").strip().upper()
    return {"CRITICAL": "Critical", "HIGH": "High", "NORMAL": "Normal"}.get(raw, raw.title() or "Normal")


def _humanize_evidence(val: Any) -> str:
    raw = str(val or "").strip().upper()
    return {"READY": "✅ Ready", "PENDING": "⏳ Pending", "MISSING": "❌ Missing"}.get(raw, raw.title())


def _next_open_case_id(snapshot: dict[str, Any]) -> str:
    for row in snapshot.get("open_cases") or []:
        cid = str(row.get("case_id") or "").strip()
        if cid:
            return cid
    return "RCO-2026-0093"


@st.cache_resource(show_spinner=False)
def get_agent_bridge() -> AsyncAgentBridge:
    return AsyncAgentBridge()


def init_state() -> None:
    if "session_id" not in st.session_state:
        st.session_state.session_id = f"desk-{uuid.uuid4().hex[:8]}"
    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": (
                    "Hi! I'm your **DwellGuard Recovery Desk** team. I can explain carrier "
                    "free-time rules, pinpoint where demurrage & detention leakage is hiding, "
                    "inspect open recovery cases and their deadlines, and file a dispute for a "
                    "specific case through our one gated action.\n\n"
                    "Pick a quick question above or ask me anything below."
                ),
                "agents": [ROOT_AGENT_NAME],
                "layers": [1, 2, 3, 4, 5],
                "tools": [],
            }
        ]
    if "active_layers" not in st.session_state:
        st.session_state.active_layers = [1, 2, 3, 4, 5]
    if "pending_prompt" not in st.session_state:
        st.session_state.pending_prompt = None
    if "filed_banner" not in st.session_state:
        st.session_state.filed_banner = None
    if "dashboard_snapshot" not in st.session_state:
        st.session_state.dashboard_snapshot = fetch_dashboard_snapshot()


def refresh_snapshot() -> None:
    st.session_state.dashboard_snapshot = fetch_dashboard_snapshot()


# ---------------------------------------------------------------------------
# Header stack ribbon & KPI cards
# ---------------------------------------------------------------------------

def render_stack_ribbon(active_layers: list[int]) -> None:
    chips = []
    for num, label, accent, ink, tint in STACK_LAYERS:
        cls = "active" if num in active_layers else ""
        chips.append(
            f'<span class="stack-chip {cls}" '
            f'style="--accent:{accent};--ink:{ink};--tint:{tint};">'
            f'<span class="stack-dot"></span>{html.escape(label)}</span>'
        )
    st.markdown(
        '<div class="stack-ribbon">'
        '<span class="stack-caption">Control Plane</span>'
        f'{"".join(chips)}'
        "</div>",
        unsafe_allow_html=True,
    )


def render_kpis(snapshot: dict[str, Any]) -> None:
    kpis = snapshot.get("kpis") or {}
    open_cases = int(kpis.get("open_cases") or 0)
    recoverable_now = float(kpis.get("recoverable_now_usd") or 0.0)
    critical_cases = int(kpis.get("deadline_critical_cases") or 0)
    critical_usd = float(kpis.get("deadline_critical_usd") or 0.0)
    filed_disputes = int(kpis.get("filed_disputes") or 0)
    secured = float(kpis.get("recovery_secured_usd") or 0.0)
    recovered_cases = int(kpis.get("recovered_cases") or 0)
    as_of = str(kpis.get("as_of_date") or "—")

    region_rows = snapshot.get("region_leakage") or []
    invoices = sum(int(float(r.get("invoices_audited") or 0)) for r in region_rows)
    billed = sum(float(r.get("billed_usd") or 0.0) for r in region_rows)
    leaked = sum(float(r.get("leaked_usd") or 0.0) for r in region_rows)
    leak_rate = (100.0 * leaked / billed) if billed else 0.0

    cards = [
        (
            "Open At-Risk Cases",
            f"{open_cases} case{'s' if open_cases != 1 else ''}",
            f"{_fmt_usd(recoverable_now)} recoverable now · as of {as_of}",
            "Recovery Ops Core · live read-only",
            G_RED, G_RED_DARK, G_RED_TINT,
        ),
        (
            "Leakage Found in Audit Scope",
            _fmt_compact_usd(leaked),
            f"{leak_rate:.1f}% of {_fmt_compact_usd(billed)} billed · {invoices:,} invoices audited",
            "Leakage Warehouse · read-only",
            G_YELLOW, G_YELLOW_DARK, G_YELLOW_TINT,
        ),
        (
            "Deadline Watch (≤ 7 days)",
            f"{critical_cases} case{'s' if critical_cases != 1 else ''}",
            f"{_fmt_usd(critical_usd)} expiring soon · file before deadline",
            "Policy DMG-POL-2026-02 · Ops Core",
            G_BLUE, G_BLUE_DARK, G_BLUE_TINT,
        ),
        (
            "Recovery Secured",
            _fmt_compact_usd(secured),
            f"{filed_disputes} disputes filed · {recovered_cases} recovered to date",
            "Gated action + immutable ledger",
            G_GREEN, G_GREEN_DARK, G_GREEN_TINT,
        ),
    ]

    cols = st.columns(4, gap="medium")
    for col, (label, val, context, source, accent, ink, tint) in zip(cols, cards):
        with col:
            st.markdown(
                f'<div class="kpi-card" style="--accent:{accent};--ink:{ink};--tint:{tint};">'
                f"<div>"
                f'<div class="kpi-label">{html.escape(label)}</div>'
                f'<div class="kpi-val">{html.escape(val)}</div>'
                f'<div class="kpi-context">{html.escape(context)}</div>'
                f"</div>"
                f'<div class="source-pill"><span class="source-dot"></span>{html.escape(source)}</div>'
                f"</div>",
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# Left pane: Live Recovery Queue, Leakage, Ledger
# ---------------------------------------------------------------------------

def _style_fig(fig: Any, height: int, legend: bool = True) -> None:
    fig.update_traces(textfont=dict(size=11, color="#FFFFFF"))
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=16, t=30 if legend else 14, b=8),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        xaxis=dict(title="", showgrid=True, gridcolor="#F1F3F4", tickprefix="$", tickfont=dict(size=11, color=G_INK)),
        yaxis=dict(title="", tickfont=dict(size=12, color=G_INK)),
        legend=dict(
            title="",
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            font=dict(size=12),
        ),
        showlegend=legend,
        font=dict(family="Google Sans, Inter, Roboto, sans-serif", color=G_INK),
    )


def render_pulse_pane(snapshot: dict[str, Any]) -> None:
    st.markdown('<div class="pane-title">Live Recovery Desk &amp; Leakage Pulse</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="pane-sub">Open at-risk disputes, where carrier billing errors concentrate, and every filed recovery</div>',
        unsafe_allow_html=True,
    )

    if not snapshot.get("connected"):
        st.warning(
            f"Waiting for MCP Toolbox connection at `{TOOLBOX_URL}`. "
            f"Details: {snapshot.get('error') or 'Check the Toolbox server log.'}"
        )
        return

    queue_df = pd.DataFrame(snapshot.get("open_cases") or [])
    region_df = pd.DataFrame(snapshot.get("region_leakage") or [])
    carrier_df = pd.DataFrame(snapshot.get("carrier_scorecard") or [])
    issue_df = pd.DataFrame(snapshot.get("issue_breakdown") or [])
    ledger_df = pd.DataFrame(snapshot.get("ledger") or [])

    tab_queue, tab_leakage, tab_ledger = st.tabs(
        ["Live Recovery Queue", "Leakage by Region & Carrier", "Filed Disputes Ledger"]
    )

    # ------------------------------------------------------------------
    # TAB 1: Live Recovery Queue
    # ------------------------------------------------------------------
    with tab_queue:
        if not queue_df.empty and "region" in queue_df.columns:
            work_all = queue_df.copy()
            work_all["expected_recovery_usd"] = pd.to_numeric(
                work_all["expected_recovery_usd"], errors="coerce"
            ).fillna(0.0)
            work_all["days_to_deadline"] = pd.to_numeric(
                work_all["days_to_deadline"], errors="coerce"
            ).fillna(0).astype(int)

            regions = ["All regions"] + sorted(work_all["region"].dropna().unique().tolist())
            selected_region = st.selectbox(
                "Filter queue by region",
                regions,
                key="queue_region_filter",
                label_visibility="collapsed",
            )
            work = work_all if selected_region == "All regions" else work_all[work_all["region"] == selected_region].copy()
            work["Priority"] = work["priority"].map(_humanize_priority)

            if work.empty:
                st.info("No open at-risk cases in this region right now.")
            else:
                grouped = (
                    work.groupby(["region", "Priority"], as_index=False)["expected_recovery_usd"]
                    .sum()
                    .sort_values("expected_recovery_usd", ascending=True)
                )
                grouped["label_usd"] = grouped["expected_recovery_usd"].map(_fmt_compact_usd)

                st.markdown(
                    '<div class="chart-note"><b>Recoverable Now by Region &amp; Deadline Priority</b> · '
                    "Live Recovery Ops Core via MCP Toolbox (open cases only)</div>",
                    unsafe_allow_html=True,
                )
                fig_queue = px.bar(
                    grouped,
                    x="expected_recovery_usd",
                    y="region",
                    color="Priority",
                    orientation="h",
                    barmode="stack",
                    text="label_usd",
                    color_discrete_map={"Critical": G_RED, "High": G_YELLOW, "Normal": G_BLUE},
                    category_orders={"Priority": ["Critical", "High", "Normal"]},
                )
                fig_queue.update_traces(textposition="auto", marker_line_width=0)
                _style_fig(fig_queue, 190)
                st.plotly_chart(fig_queue, width="stretch", config={"displayModeBar": False})

                queue_display = pd.DataFrame(
                    {
                        "Case": work["case_id"],
                        "Carrier": work["carrier_name"],
                        "Region": work["region"],
                        "Root Cause": work["issue_type"].map(_humanize_issue),
                        "Days Left": work["days_to_deadline"].map(_fmt_days_left),
                        "Expected Recovery": work["expected_recovery_usd"].map(_fmt_usd),
                        "Evidence": work["evidence_status"].map(_humanize_evidence),
                        "Next Step": work["recommended_action"].map(_humanize_action),
                    }
                )
                st.dataframe(queue_display, width="stretch", hide_index=True, height=275)
                st.caption(
                    "🔴 Critical = deadline within 7 days · 🟠 High = within 21 days · "
                    "Evidence Ready means the dispute package is assembled. "
                    "Ask the copilot to file any specific Case ID."
                )
        else:
            st.success("No open at-risk recovery cases right now — the desk is clear.")

    # ------------------------------------------------------------------
    # TAB 2: Leakage by Region, Carrier & Root Cause
    # ------------------------------------------------------------------
    with tab_leakage:
        if not region_df.empty and "region" in region_df.columns:
            reg = region_df.copy()
            reg["leaked_usd"] = pd.to_numeric(reg["leaked_usd"], errors="coerce").fillna(0.0)
            reg["billed_usd"] = pd.to_numeric(reg["billed_usd"], errors="coerce").fillna(0.0)
            reg = reg.sort_values("leaked_usd", ascending=False)
            reg["label_usd"] = reg["leaked_usd"].map(_fmt_compact_usd)

            st.markdown(
                '<div class="chart-note"><b>Identified Leakage by Region</b> · '
                "Read-only Leakage Warehouse (audited D&amp;D invoices)</div>",
                unsafe_allow_html=True,
            )
            fig_region = px.bar(
                reg,
                x="region",
                y="leaked_usd",
                text="label_usd",
                color="region",
                color_discrete_sequence=[G_BLUE, G_RED, G_YELLOW, G_GREEN],
            )
            fig_region.update_traces(textposition="outside", cliponaxis=False, textfont=dict(size=11, color=G_INK))
            _style_fig(fig_region, 200, legend=False)
            fig_region.update_layout(yaxis=dict(title="", showgrid=True, gridcolor="#F1F3F4", tickprefix="$"))
            st.plotly_chart(fig_region, width="stretch", config={"displayModeBar": False})
        else:
            st.info("No regional leakage summary returned by the warehouse.")

        if not carrier_df.empty:
            car = carrier_df.copy()
            for col in ("billed_usd", "leaked_usd", "leakage_rate_pct", "invoice_error_rate_pct"):
                if col in car.columns:
                    car[col] = pd.to_numeric(car[col], errors="coerce").fillna(0.0)
            st.markdown(
                '<div class="chart-note" style="margin-top:0.35rem;"><b>Carrier Leakage Scorecard</b> · '
                "Ranked by identified leakage USD</div>",
                unsafe_allow_html=True,
            )
            carrier_display = pd.DataFrame(
                {
                    "Carrier": car["carrier_name"],
                    "Invoices Audited": car["invoices_audited"].map(lambda v: f"{int(float(v)):,}"),
                    "Billed": car["billed_usd"].map(_fmt_compact_usd),
                    "Leakage Found": car["leaked_usd"].map(_fmt_usd),
                    "Leakage Rate": car["leakage_rate_pct"].map(lambda v: f"{v:.1f}%"),
                    "Error Rate": car["invoice_error_rate_pct"].map(lambda v: f"{v:.1f}%"),
                }
            )
            st.dataframe(carrier_display, width="stretch", hide_index=True, height=172)

        if not issue_df.empty:
            iss = issue_df.copy()
            iss["leaked_usd"] = pd.to_numeric(iss["leaked_usd"], errors="coerce").fillna(0.0)
            iss["avg_overcharge_usd"] = pd.to_numeric(iss["avg_overcharge_usd"], errors="coerce").fillna(0.0)
            iss = iss.sort_values("leaked_usd", ascending=False)
            st.markdown(
                '<div class="chart-note" style="margin-top:0.35rem;"><b>Root Causes of Leakage</b> · '
                "Mapped to the governing policy reference</div>",
                unsafe_allow_html=True,
            )
            issue_display = pd.DataFrame(
                {
                    "Root Cause": iss["issue_type"].map(_humanize_issue),
                    "Policy": iss["policy_ref"].fillna("—"),
                    "Invoice Lines": iss["invoice_lines"].map(lambda v: f"{int(float(v)):,}"),
                    "Leakage Found": iss["leaked_usd"].map(_fmt_usd),
                    "Avg Overcharge": iss["avg_overcharge_usd"].map(_fmt_usd),
                }
            )
            st.dataframe(issue_display, width="stretch", hide_index=True, height=265)

    # ------------------------------------------------------------------
    # TAB 3: Filed Disputes Ledger (immutable audit trail)
    # ------------------------------------------------------------------
    with tab_ledger:
        if not ledger_df.empty:
            led = ledger_df.copy()
            led["recovery_amount_usd"] = pd.to_numeric(
                led["recovery_amount_usd"], errors="coerce"
            ).fillna(0.0)
            st.markdown(
                '<div class="chart-note"><b>Recovery Audit Ledger</b> · '
                "Most recent 25 filed disputes (every gated action appends here)</div>",
                unsafe_allow_html=True,
            )
            led_display = pd.DataFrame(
                {
                    "Case": led["case_id"],
                    "Carrier": led.get("carrier_name", ""),
                    "Region": led.get("region", ""),
                    "Recovery": led["recovery_amount_usd"].map(_fmt_usd),
                    "Policy": led["policy_ref"],
                    "Filed By": led["actor_id"],
                    "Filed At (UTC)": led["created_at"].astype(str).str.replace("T", " ").str.replace("Z", ""),
                }
            )
            st.dataframe(led_display, width="stretch", hide_index=True, height=420)
            st.caption(
                "Filed disputes move a case from At Risk to Filed in the same transaction "
                "that appends its ledger row — guarded by SQLite triggers."
            )
        else:
            st.info(
                "No disputes filed yet. Use the **File dispute** quick-ask button on the right "
                "to watch the recovery team file one and log it here live."
            )


# ---------------------------------------------------------------------------
# Right pane: multi-agent copilot
# ---------------------------------------------------------------------------

def render_chat_pane(snapshot: dict[str, Any]) -> None:
    st.markdown('<div class="pane-title">Ask Your Recovery Desk Team</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="pane-sub">Google ADK Multi-Agent Copilot · MCP Toolbox · '
        f"Gemini Enterprise Agent Platform (<code>{html.escape(MODEL_NAME)}</code>)</div>",
        unsafe_allow_html=True,
    )

    target_case = _next_open_case_id(snapshot)
    starter_prompts = [
        (
            "📘 What are our free-time rules?",
            "What are our contract free-time rules for demurrage and detention, and which "
            "carriers exclude weekends and holidays? Cite the policy references.",
        ),
        (
            "🔎 Where is leakage concentrated?",
            "Where is our D&D leakage concentrated by region, carrier, and root cause? "
            "Summarize the top findings with dollars and the policy references.",
        ),
        (
            "⏰ Which cases need action now?",
            "Which open recovery cases need action in the next 7 days? List them with "
            "deadlines, amounts, and what evidence we need.",
        ),
        (
            f"⚡ File dispute for {target_case}",
            f"File a dispute for case {target_case} now using our gated action and report "
            "the updated recovery KPIs.",
        ),
    ]

    r1c1, r1c2 = st.columns(2, gap="small")
    r2c1, r2c2 = st.columns(2, gap="small")
    for idx, (col, (label, prompt_text)) in enumerate(
        zip([r1c1, r1c2, r2c1, r2c2], starter_prompts)
    ):
        with col:
            if st.button(label, key=f"starter_{idx}", width="stretch"):
                st.session_state.pending_prompt = prompt_text

    chat_box = st.container(height=470, border=True)
    with chat_box:
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                if msg["role"] == "assistant" and msg.get("agents"):
                    badges = []
                    for ag in msg["agents"]:
                        title, tint, ink, accent = AGENT_BADGES.get(
                            ag, (ag, G_BLUE_TINT, G_BLUE_DARK, G_BLUE)
                        )
                        badges.append(
                            f'<span class="agent-badge" '
                            f'style="background:{tint};color:{ink};border:1px solid {accent};">'
                            f"{html.escape(title)}</span>"
                        )
                    st.markdown("".join(badges), unsafe_allow_html=True)

                st.markdown(msg["content"])

                if msg.get("tools"):
                    with st.expander(f"Behind the scenes · {len(msg['tools'])} live data check(s)"):
                        for t in msg["tools"]:
                            gate = "Verified Action" if t["is_write_action"] else "Read-only"
                            args_txt = json.dumps(t["args"], ensure_ascii=False, default=str)
                            st.markdown(
                                f"- **{gate}** via `{t['tool_name']}` "
                                f"*(agent: `{t['agent']}`, args: `{args_txt}`)*"
                            )

    typed_prompt = st.chat_input(
        f"Ask about free-time rules, leakage hotspots, open cases, or say 'File dispute for {target_case}'..."
    )
    active_prompt = typed_prompt or st.session_state.pending_prompt
    if active_prompt:
        st.session_state.pending_prompt = None
        st.session_state.filed_banner = None
        st.session_state.messages.append({"role": "user", "content": active_prompt})

        with st.spinner("Checking Policy Context, Leakage Warehouse, and Recovery Ops Core..."):
            try:
                before_kpis = dict(snapshot.get("kpis") or {})
                bridge = get_agent_bridge()
                result = bridge.chat(
                    prompt=active_prompt,
                    session_id=st.session_state.session_id,
                )
                st.session_state.active_layers = result.layers_activated
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": result.reply,
                        "agents": result.agents_invoked,
                        "tools": [
                            {
                                "agent": t.agent,
                                "tool_name": t.tool_name,
                                "args": t.args,
                                "is_write_action": t.is_write_action,
                            }
                            for t in result.tool_calls
                        ],
                    }
                )
                if result.triggered_action:
                    refresh_snapshot()
                    after_kpis = st.session_state.dashboard_snapshot.get("kpis") or {}
                    filed_before = int(before_kpis.get("filed_disputes") or 0)
                    filed_after = int(after_kpis.get("filed_disputes") or 0)
                    secured_delta = float(after_kpis.get("recovery_secured_usd") or 0.0) - float(
                        before_kpis.get("recovery_secured_usd") or 0.0
                    )
                    if filed_after > filed_before:
                        write_call = next(
                            (t for t in result.tool_calls if t.is_write_action), None
                        )
                        filed_case = (write_call.args.get("case_id") if write_call else None) or "the case"
                        st.session_state.filed_banner = {
                            "kind": "success",
                            "text": (
                                f"Dispute filed for {filed_case} — {_fmt_usd(secured_delta)} moved "
                                "into Recovery Secured, the case is now Filed, and a new row was "
                                "appended to the audit ledger. KPIs refreshed."
                            ),
                        }
                    else:
                        st.session_state.filed_banner = {
                            "kind": "warn",
                            "text": (
                                "The gated filing action did not change any case. It may already be "
                                "filed, closed, or ineligible (evidence not READY). Check the queue "
                                "and the copilot's explanation."
                            ),
                        }
            except Exception as exc:
                st.session_state.messages.append(
                    {
                        "role": "assistant",
                        "content": (
                            f"Could not complete that request: `{exc}`\n\n"
                            "Check that MCP Toolbox is running and your Google Cloud credentials "
                            "are active (Application Default Credentials)."
                        ),
                        "agents": [ROOT_AGENT_NAME],
                        "tools": [],
                    }
                )
        st.rerun()


def main() -> None:
    init_state()

    # Signature Google 4-color bar + clean executive header
    st.markdown('<div class="google-bar"></div>', unsafe_allow_html=True)
    h_left, h_right = st.columns([5.2, 1.1])
    with h_left:
        st.markdown(
            '<div class="hero-title">DwellGuard Command Center</div>'
            '<div class="hero-sub">Ocean-freight Demurrage &amp; Detention recovery · turning '
            "carrier billing errors into recovered cash with a governed multi-agent team</div>",
            unsafe_allow_html=True,
        )
    with h_right:
        if st.button("↻ Refresh", width="stretch", type="primary"):
            st.session_state.filed_banner = None
            refresh_snapshot()
            st.rerun()

    # Slim 1-line control-plane indicator showing active layers
    render_stack_ribbon(st.session_state.active_layers)

    banner = st.session_state.filed_banner
    if banner:
        cls = "filed-banner" if banner.get("kind") == "success" else "warn-banner"
        st.markdown(
            f'<div class="{cls}">{html.escape(banner.get("text", ""))}</div>',
            unsafe_allow_html=True,
        )

    # 4 plain-English business metric cards tagged with their data source
    render_kpis(st.session_state.dashboard_snapshot)
    st.markdown('<div style="height:16px;"></div>', unsafe_allow_html=True)

    # Spacious 2-column layout: Live Desk (Left) + AI Team (Right)
    left_col, right_col = st.columns([1.25, 1.0], gap="large")
    with left_col:
        render_pulse_pane(st.session_state.dashboard_snapshot)
    with right_col:
        render_chat_pane(st.session_state.dashboard_snapshot)


if __name__ == "__main__":
    main()
