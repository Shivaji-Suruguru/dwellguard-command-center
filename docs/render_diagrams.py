#!/usr/bin/env python3
"""Renders the DwellGuard Command Center documentation diagrams.

Pure Pillow + local fonts, Google Material palette, deterministic output.
Run from the repo root:

    python docs/render_diagrams.py

Outputs three 1600x900 PNGs under docs/images/:
  * arch_dwellguard_command_center.png
  * multi_agent_mcp_flow.png
  * closed_loop_gated_action.png
"""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "images"

W, H = 1600, 900

# Official Google Material palette
BLUE = "#4285F4"
BLUE_D = "#1967D2"
BLUE_T = "#E8F0FE"
RED = "#EA4335"
RED_D = "#C5221F"
RED_T = "#FCE8E6"
YEL = "#FBBC04"
YEL_D = "#B06000"
YEL_T = "#FEF7E0"
GRN = "#34A853"
GRN_D = "#137333"
GRN_T = "#E6F4EA"
INK = "#202124"
MUT = "#5F6368"
BORDER = "#DADCE0"
SOFT = "#F8F9FA"
WHITE = "#FFFFFF"

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

_WIN_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
_FONT_FILES = {
    "regular": ["segoeui.ttf", "DejaVuSans.ttf", "arial.ttf"],
    "semibold": ["seguisb.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
    "bold": ["segoeuib.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
    "mono": ["consola.ttf", "DejaVuSansMono.ttf", "cour.ttf"],
    "monobold": ["consolab.ttf", "DejaVuSansMono-Bold.ttf", "courbd.ttf"],
}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    candidates = []
    for name in _FONT_FILES[weight]:
        candidates.append(_WIN_FONTS / name)
        candidates.append(Path("/usr/share/fonts/truetype/dejavu") / name)
    chosen = None
    for path in candidates:
        if path.is_file():
            chosen = path
            break
    f = (
        ImageFont.truetype(str(chosen), size)
        if chosen
        else ImageFont.load_default(size=size)
    )
    _FONT_CACHE[key] = f
    return f


def new_canvas(title: str, subtitle: str) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)
    seg = W // 4
    for i, color in enumerate((BLUE, RED, YEL, GRN)):
        d.rectangle((i * seg, 0, (i + 1) * seg, 8), fill=color)
    d.text((50, 28), title, font=font("bold", 36), fill=INK)
    d.text((50, 80), subtitle, font=font("regular", 17), fill=MUT)
    d.line((50, 120, W - 50, 120), fill="#E8EAED", width=2)
    return img, d


def rrect(
    d: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: str | None,
    outline: str | None,
    width: int = 2,
    radius: int = 16,
) -> None:
    d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def ctext(d: ImageDraw.ImageDraw, cx: float, y: float, text: str, f, fill: str) -> None:
    w = d.textlength(text, font=f)
    d.text((cx - w / 2, y), text, font=f, fill=fill)


def wrap(d: ImageDraw.ImageDraw, text: str, f, max_w: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if d.textlength(trial, font=f) <= max_w or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def stack_center(
    d: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    lines: list[tuple[str, ImageFont.FreeTypeFont, str]],
    pad_x: int = 14,
    gap: int = 6,
    top_offset: int | None = None,
) -> None:
    """Draws lines centered horizontally inside box, stacked vertically."""
    x0, y0, x1, y1 = box
    cx = (x0 + x1) / 2
    wrapped: list[tuple[str, ImageFont.FreeTypeFont, str]] = []
    for text, f, fill in lines:
        for piece in wrap(d, text, f, (x1 - x0) - 2 * pad_x):
            wrapped.append((piece, f, fill))
    heights = []
    for text, f, _ in wrapped:
        bb = d.textbbox((0, 0), text, font=f)
        heights.append(bb[3] - bb[1])
    total = sum(heights) + gap * (len(wrapped) - 1)
    if top_offset is None:
        y = y0 + ((y1 - y0) - total) / 2 - 2
    else:
        y = y0 + top_offset
    for (text, f, fill), h in zip(wrapped, heights):
        bb = d.textbbox((0, 0), text, font=f)
        tw = bb[2] - bb[0]
        d.text((cx - tw / 2 - bb[0], y - bb[1]), text, font=f, fill=fill)
        y += h + gap


def arrow(
    d: ImageDraw.ImageDraw,
    p1: tuple[float, float],
    p2: tuple[float, float],
    color: str = INK,
    width: int = 4,
    head: int = 15,
) -> None:
    import math

    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return
    ux, uy = dx / length, dy / length
    bx, by = p2[0] - ux * head, p2[1] - uy * head
    d.line((p1[0], p1[1], bx, by), fill=color, width=width)
    px, py = -uy, ux
    left = (bx + px * head * 0.55, by + py * head * 0.55)
    right = (bx - px * head * 0.55, by - py * head * 0.55)
    d.polygon([p2, left, right], fill=color)


def label_pill(
    d: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    fill: str,
    ink: str = WHITE,
    size: int = 13,
    pad_x: int = 10,
    pad_y: int = 4,
) -> tuple[int, int, int, int]:
    f = font("semibold", size)
    tw = d.textlength(text, font=f)
    box = (cx - tw / 2 - pad_x, cy - size / 2 - pad_y, cx + tw / 2 + pad_x, cy + size / 2 + pad_y + 2)
    rrect(d, (int(box[0]), int(box[1]), int(box[2]), int(box[3])), fill, None, radius=999)
    ctext(d, cx, box[1] + pad_y - 2, text, f, ink)
    return box


# ---------------------------------------------------------------------------
# Diagram 1 — Architecture
# ---------------------------------------------------------------------------

def render_architecture(path: Path) -> None:
    img, d = new_canvas(
        "DwellGuard Command Center — Architecture",
        "Project 5 pattern extended to ocean-freight Demurrage & Detention recovery · "
        "Google ADK + MCP Toolbox + local-first SQLite on Cloud Run",
    )

    # Column A — Streamlit UI
    rrect(d, (50, 160, 330, 690), BLUE_T, BLUE, 3)
    ctext(d, 190, 178, "Streamlit UI", font("bold", 25), BLUE_D)
    ctext(d, 190, 214, "one tab · Google-colored", font("regular", 14), MUT)
    chips = [
        "4 business KPI cards",
        "Live Recovery Queue tab",
        "Leakage by Region & Carrier",
        "Filed Disputes Ledger",
        "Copilot chat + layer ribbon",
        "Auto-refresh after filing",
    ]
    y = 252
    for chip in chips:
        rrect(d, (64, y, 316, y + 44), WHITE, BORDER, 1, radius=12)
        ctext(d, 190, y + 11, chip, font("regular", 15), INK)
        y += 52
    stack_center(
        d,
        (60, 600, 320, 680),
        [
            ("dwellguard_agent/runtime.py", font("mono", 13), BLUE_D),
            ("persistent ADK event loop bridge", font("regular", 13), MUT),
            ("+ direct read-only snapshot loader", font("regular", 13), MUT),
        ],
        gap=4,
    )

    arrow(d, (332, 425), (388, 425), BLUE, 5)

    # Column B — Google ADK team
    rrect(d, (390, 160, 760, 690), BLUE_T, BLUE, 3)
    ctext(d, 575, 178, "Google ADK Multi-Agent Team", font("bold", 24), BLUE_D)
    ctext(d, 575, 213, "gemini-3.8-flash · 4 agents", font("regular", 14), MUT)

    rrect(d, (410, 250, 740, 316), BLUE, None, radius=14)
    stack_center(
        d,
        (410, 250, 740, 316),
        [
            ("DwellGuard Command Agent", font("bold", 17), WHITE),
            ("orchestrator · routes & synthesizes", font("regular", 13), BLUE_T),
        ],
        gap=2,
    )
    agents = [
        (334, RED_T, RED, RED_D, "Policy & Contract Guide", "policy + contract lookups · read-only"),
        (416, YEL_T, YEL, YEL_D, "Leakage Analyst", "invoice-audit analytics · read-only"),
        (498, GRN_T, GRN, GRN_D, "Recovery Ops", "live queue, KPIs & gated filing"),
    ]
    for top, tint, accent, ink, title, sub in agents:
        rrect(d, (410, top, 740, top + 66), tint, accent, 2, radius=14)
        stack_center(
            d,
            (410, top, 740, top + 66),
            [(title, font("bold", 17), ink), (sub, font("regular", 13), INK)],
            gap=2,
        )
    stack_center(
        d,
        (410, 578, 740, 672),
        [
            ("Each specialist is wired to only its own", font("regular", 14), MUT),
            ("least-privilege MCP toolset —", font("regular", 14), MUT),
            ("no shared write access, no raw SQL", font("semibold", 14), BLUE_D),
        ],
        gap=3,
    )

    arrow(d, (762, 425), (808, 425), BLUE, 5)
    label_pill(d, 785, 404, "MCP", BLUE, WHITE, 11, 6, 2)

    # Column C — MCP Toolbox
    rrect(d, (810, 160, 1150, 690), BLUE_T, BLUE, 3)
    ctext(d, 980, 178, "MCP Toolbox for Databases", font("bold", 23), BLUE_D)
    ctext(d, 980, 213, "4 toolsets · 13 tools · loopback :5000", font("regular", 14), MUT)

    toolsets = [
        (250, 318, RED, RED_D, "policy_guardian_toolset", "3 read-only · policy + contract terms"),
        (330, 398, YEL, YEL_D, "leakage_analyst_toolset", "5 read-only · warehouse analytics"),
        (410, 478, GRN, GRN_D, "evidence_auditor_toolset", "5 read-only · live ops inspection"),
    ]
    for top, bottom, accent, ink, name, sub in toolsets:
        rrect(d, (830, top, 1130, bottom), WHITE, accent, 2, radius=14)
        stack_center(
            d,
            (830, top, 1130, bottom),
            [(name, font("monobold", 14), ink), (sub, font("regular", 13), MUT)],
            gap=2,
        )

    rrect(d, (830, 492, 1130, 585), WHITE, BLUE, 3, radius=14)
    stack_center(
        d,
        (830, 492, 1130, 585),
        [
            ("recovery_ops_action_toolset", font("monobold", 14), BLUE_D),
            ("1 gated write · ops_file_dispute", font("semibold", 13), INK),
            ("requires explicit case_id", font("regular", 12), MUT),
        ],
        gap=2,
    )
    stack_center(
        d,
        (826, 600, 1134, 676),
        [
            ("readOnlyHint: true on all 12 read", font("regular", 13), MUT),
            ("tools · readOnly: false only for", font("regular", 13), MUT),
            ("the single gated action source", font("regular", 13), MUT),
        ],
        gap=2,
    )

    # Column D — data stores
    stores = [
        (160, 285, RED_T, RED, 2, "Policy Context Set", RED_D, [
            ("dwellguard_policy.db · SQLite + FTS5", font("regular", 14), INK),
            ("10 governed policy documents", font("regular", 13), MUT),
            ("policy_search · policy_lookup", font("mono", 13), MUT),
        ]),
        (295, 420, YEL_T, YEL, 2, "Leakage Warehouse", YEL_D, [
            ("dwellguard_wh.db · SQLite read-only", font("regular", 14), INK),
            ("1,434 audited invoices · 4 carriers", font("regular", 13), MUT),
            ("region · carrier · root cause · audit", font("regular", 13), MUT),
        ]),
        (430, 555, GRN_T, GRN, 2, "Recovery Ops Core", GRN_D, [
            ("dwellguard_ops.db · SQLite read-only", font("regular", 14), INK),
            ("18 open cases · $27,139.45 at risk", font("regular", 13), MUT),
            ("KPIs · queue · evidence pack · ledger", font("regular", 13), MUT),
        ]),
        (565, 690, BLUE_T, BLUE, 3, "Gated Action (only write)", BLUE_D, [
            ("ops_file_dispute(case_id, actor_id)", font("mono", 13), INK),
            ("SQLite triggers: guard + apply", font("regular", 13), MUT),
            ("atomic ledger row + status FILED", font("regular", 13), MUT),
        ]),
    ]
    for top, bottom, tint, accent, width, title, ink, lines in stores:
        rrect(d, (1200, top, 1550, bottom), tint, accent, width, radius=14)
        stack_center(
            d,
            (1194, top + 4, 1556, bottom),
            [(title, font("bold", 18), ink), *lines],
            gap=3,
        )

    arrow(d, (1150, 284), (1198, 224), RED, 4, 13)
    arrow(d, (1150, 364), (1198, 358), YEL, 4, 13)
    arrow(d, (1150, 446), (1198, 492), GRN, 4, 13)
    arrow(d, (1150, 530), (1198, 628), BLUE, 5, 13)

    # Footer band
    rrect(d, (50, 730, 1550, 852), SOFT, "#E8EAED", 2, radius=16)
    ctext(
        d, 800, 748,
        "Gemini Enterprise Agent Platform · Gemini 3.8 Flash · Cloud Run · synthetic snapshot as of 2026-12-25",
        font("bold", 18), INK,
    )
    ctext(
        d, 800, 784,
        "$2,396,380.53 billed audited  ·  $209,090.53 identified leakage (8.73%)  ·  "
        "$106,107.05 recovery secured  ·  $27,139.45 recoverable now",
        font("regular", 15), MUT,
    )
    ctext(
        d, 800, 814,
        "Deterministic dataset: data/generate_dwellguard_data.py  ·  no paid data services required",
        font("regular", 13), MUT,
    )

    img.save(path, "PNG", optimize=True)


# ---------------------------------------------------------------------------
# Diagram 2 — Multi-agent & MCP flow
# ---------------------------------------------------------------------------

def render_multi_agent_flow(path: Path) -> None:
    img, d = new_canvas(
        "Four ADK Agents, Four Least-Privilege MCP Toolsets",
        "One orchestrator routes each business question to the specialist that owns the right data layer",
    )

    # Orchestrator
    rrect(d, (430, 150, 1170, 232), BLUE, None, radius=18)
    stack_center(
        d,
        (430, 150, 1170, 232),
        [
            ("DwellGuard Command Agent · orchestrator", font("bold", 23), WHITE),
            ("routes every request to one specialist, then synthesizes a concise business answer", font("regular", 14), BLUE_T),
        ],
        gap=3,
    )

    cols = [
        dict(
            x0=60, x1=530,
            tint=RED_T, accent=RED, ink=RED_D,
            title="Policy & Contract Guide",
            role="read-only · governed policy context",
            strip="policy_guardian_toolset · 3 read tools",
            strip_fill=RED,
            tools=[
                "policy_search(query)",
                "policy_lookup(policy_ref)",
                "wh_get_carrier_contract(carrier_ref)",
            ],
            store_title="Policy Context Set",
            store_sub="dwellguard_policy.db (FTS5) + carrier_contracts",
            note="Answers: free days, holiday exclusion, waivers, rate caps, KPI definitions",
            arrow_x=330,
            arrow_color=RED,
        ),
        dict(
            x0=565, x1=1035,
            tint=YEL_T, accent=YEL, ink=YEL_D,
            title="Leakage Analyst",
            role="read-only · invoice-audit warehouse",
            strip="leakage_analyst_toolset · 5 read tools",
            strip_fill=YEL_D,
            tools=[
                "wh_get_leakage_by_region()",
                "wh_get_carrier_scorecard()",
                "wh_get_issue_breakdown()",
                "wh_get_carrier_contract(carrier_ref)",
                "wh_get_invoice_audit(invoice_id)",
            ],
            store_title="Leakage Warehouse",
            store_sub="dwellguard_wh.db · 4 tables · 1,434 invoices",
            note="Answers: where leakage concentrates by region, carrier and root cause",
            arrow_x=800,
            arrow_color=YEL,
        ),
        dict(
            x0=1070, x1=1540,
            tint=GRN_T, accent=GRN, ink=GRN_D,
            title="Recovery Ops",
            role="live queue + the ONE gated action",
            strip="evidence_auditor_toolset · 5 read tools",
            strip_fill=GRN_D,
            tools=[
                "ops_get_recovery_kpis()",
                "ops_list_open_cases(region)",
                "ops_get_case_details(case_id)",
                "ops_build_evidence_pack(case_id)",
                "ops_get_recovery_ledger()",
            ],
            store_title="Recovery Ops Core",
            store_sub="dwellguard_ops.db · guarded by SQLite triggers",
            note="Answers: open cases, deadlines, evidence, KPIs and gated filing",
            arrow_x=1250,
            arrow_color=GRN,
        ),
    ]

    for col in cols:
        x0, x1 = col["x0"], col["x1"]
        # header
        rrect(d, (x0, 290, x1, 366), col["tint"], col["accent"], 3, radius=16)
        stack_center(
            d,
            (x0, 290, x1, 366),
            [(col["title"], font("bold", 21), col["ink"]), (col["role"], font("regular", 13), INK)],
            gap=2,
        )
        # strip
        rrect(d, (x0 + 18, 382, x1 - 18, 418), col["strip_fill"], None, radius=999)
        ctext(d, (x0 + x1) / 2, 389, col["strip"], font("semibold", 14), WHITE)
        # tools list
        list_top = 432
        row_h = 30
        list_bottom = list_top + 16 + row_h * len(col["tools"]) + 4
        rrect(d, (x0 + 18, list_top, x1 - 18, list_bottom), WHITE, BORDER, 2, radius=14)
        ty = list_top + 12
        for tool in col["tools"]:
            ctext(d, (x0 + x1) / 2, ty, tool, font("mono", 14), INK)
            ty += row_h

        store_top = list_bottom + 12
        store_bottom = store_top + 62
        rrect(d, (x0 + 18, store_top, x1 - 18, store_bottom), col["tint"], col["accent"], 2, radius=14)
        stack_center(
            d,
            (x0 + 18, store_top, x1 - 18, store_bottom),
            [(col["store_title"], font("bold", 15), col["ink"]),
             (col["store_sub"], font("regular", 13), INK)],
            gap=2,
        )

        if col["title"] == "Recovery Ops":
            # gated action strip under the read tools list
            action_top = store_bottom + 10
            rrect(d, (x0 + 18, action_top, x1 - 18, action_top + 40), BLUE, None, radius=12)
            stack_center(
                d,
                (x0 + 18, action_top, x1 - 18, action_top + 40),
                [("+ recovery_ops_action_toolset → ops_file_dispute (write)", font("semibold", 13), WHITE)],
            )
            note_top = action_top + 48
        else:
            note_top = store_bottom + 12

        stack_center(
            d,
            (x0 + 10, note_top, x1 - 10, note_top + 44),
            [(col["note"], font("regular", 13), MUT)],
            gap=2,
        )

        arrow(d, (col["arrow_x"], 234), (col["arrow_x"], 286), col["arrow_color"], 4, 13)

    # Footer
    rrect(d, (60, 760, 1540, 850), SOFT, "#E8EAED", 2, radius=16)
    ctext(
        d, 800, 776,
        "Least-privilege by construction: all 12 read-only tools carry annotations.readOnlyHint: true",
        font("bold", 16), INK,
    )
    ctext(
        d, 800, 808,
        "Exactly ONE write tool exists in the system — ops_file_dispute(case_id, actor_id) — and it succeeds only for an "
        "AT_RISK case with READY evidence and a live deadline.",
        font("regular", 14), MUT,
    )

    img.save(path, "PNG", optimize=True)


# ---------------------------------------------------------------------------
# Diagram 3 — Closed loop gated action
# ---------------------------------------------------------------------------

def render_closed_loop(path: Path) -> None:
    img, d = new_canvas(
        "Closed Loop: One Gated Action, Atomic State Change",
        "Filing RCO-2026-0090 through ops_file_dispute — verified live against the SQLite Recovery Ops Core",
    )

    steps = [
        (50, BLUE_T, BLUE, BLUE_D, "1 · Ask", [
            ("\"File dispute for RCO-2026-0090\"", font("regular", 14), INK),
            ("explicit case_id required", font("regular", 13), MUT),
            ("agent never invents an ID", font("regular", 13), MUT),
        ]),
        (355, GRN_T, GRN, GRN_D, "2 · Inspect", [
            ("ops_get_case_details", font("mono", 13), INK),
            ("ops_build_evidence_pack", font("mono", 13), INK),
            ("AT_RISK · READY · 1 day left", font("regular", 13), MUT),
        ]),
        (660, BLUE_T, BLUE, BLUE_D, "3 · Gated action", [
            ("ops_file_dispute", font("monobold", 14), BLUE_D),
            ("(case_id, actor_id)", font("mono", 13), INK),
            ("the only write-capable tool", font("regular", 13), MUT),
        ]),
        (965, YEL_T, YEL, YEL_D, "4 · SQLite transaction", [
            ("guard trigger → INSERT ledger", font("regular", 14), INK),
            ("apply trigger → case FILED", font("regular", 14), INK),
            ("all-or-nothing, no partial state", font("regular", 13), MUT),
        ]),
        (1270, GRN_T, GRN, GRN_D, "5 · Report & refresh", [
            ("ops_get_recovery_kpis()", font("mono", 13), INK),
            ("ops_get_recovery_ledger()", font("mono", 13), INK),
            ("UI banner + KPIs refreshed", font("regular", 13), MUT),
        ]),
    ]
    step_w = 280
    for x0, tint, accent, ink, title, lines in steps:
        rrect(d, (x0, 150, x0 + step_w, 336), tint, accent, 3, radius=16)
        stack_center(
            d,
            (x0, 150, x0 + step_w, 336),
            [(title, font("bold", 19), ink), *lines],
            gap=5,
            pad_x=12,
        )
    for x in (330, 635, 940, 1245):
        arrow(d, (x + 2, 243), (x + 24, 243), MUT, 4, 12)

    # DB guardrails band
    d.text((50, 366), "Inside the database — schema-first guardrails", font=font("bold", 18), fill=INK)

    rrect(d, (50, 404, 520, 560), WHITE, RED, 2, radius=14)
    stack_center(
        d,
        (50, 404, 520, 560),
        [
            ("trg_recovery_actions_guard", font("monobold", 15), RED_D),
            ("BEFORE INSERT ON recovery_actions", font("mono", 12), MUT),
            ("Rejects the insert unless the target case is AT_RISK,", font("regular", 13), INK),
            ("evidence_status = 'READY', and deadline ≥ as_of_date.", font("regular", 13), INK),
            ("Repeat / closed / unknown case calls return null —", font("regular", 13), MUT),
            ("no ledger row, no status change, no side effect.", font("regular", 13), MUT),
        ],
        gap=3,
        pad_x=16,
    )

    rrect(d, (550, 404, 1020, 560), WHITE, BLUE, 2, radius=14)
    stack_center(
        d,
        (550, 404, 1020, 560),
        [
            ("recovery_actions — append-only ledger", font("monobold", 15), BLUE_D),
            ("One immutable row per filed dispute:", font("regular", 13), INK),
            ("case_id · recovery_amount_usd · basis_code · policy_ref", font("mono", 12), INK),
            ("actor_id ('adk-gemini-copilot') · created_at (UTC)", font("mono", 12), INK),
            ("Feeds Recovery Secured and the Filed Disputes Ledger tab.", font("regular", 13), MUT),
        ],
        gap=4,
        pad_x=16,
    )

    rrect(d, (1050, 404, 1550, 560), WHITE, GRN, 2, radius=14)
    stack_center(
        d,
        (1050, 404, 1550, 560),
        [
            ("trg_recovery_actions_apply", font("monobold", 15), GRN_D),
            ("AFTER INSERT ON recovery_actions", font("mono", 12), MUT),
            ("Flips the case in the same transaction:", font("regular", 13), INK),
            ("recovery_cases.case_status  AT_RISK → FILED", font("mono", 12), INK),
            ("filed_at = NEW.created_at", font("mono", 12), INK),
            ("Recoverable Now falls by the exact amount Recovery Secured rises.", font("regular", 13), MUT),
        ],
        gap=3,
        pad_x=16,
    )

    # Before / After cards
    before_rows = [
        ("Open at-risk cases", "18"),
        ("Recoverable Now", "$27,139.45"),
        ("Filed disputes (ledger rows)", "98"),
        ("Recovery Secured", "$106,107.05"),
    ]
    after_rows = [
        ("Open at-risk cases", "17   (−1)"),
        ("Recoverable Now", "$25,984.45   (−$1,155.00)"),
        ("Filed disputes (ledger rows)", "99   (+1)"),
        ("Recovery Secured", "$107,262.05   (+$1,155.00)"),
    ]

    def comparison_card(box, rows, header, header_ink, fill, outline, width=2):
        x0, y0, x1, y1 = box
        rrect(d, box, fill, outline, width, radius=16)
        d.text((x0 + 24, y0 + 18), header, font=font("bold", 17), fill=header_ink)
        d.line((x0 + 24, y0 + 50, x1 - 24, y0 + 50), fill=outline, width=1)
        ry = y0 + 64
        for label, value in rows:
            d.text((x0 + 24, ry), label, font=font("regular", 15), fill=MUT)
            vf = font("semibold", 16)
            vw = d.textlength(value, font=vf)
            d.text((x1 - 24 - vw, ry - 1), value, font=vf, fill=INK)
            ry += 38

    comparison_card(
        (50, 586, 730, 836),
        before_rows,
        "BEFORE — pristine snapshot (as_of 2026-12-25)",
        MUT, WHITE, BORDER,
    )
    comparison_card(
        (870, 586, 1550, 836),
        after_rows,
        "AFTER — dispute filed for RCO-2026-0090 ($1,155.00)",
        GRN_D, GRN_T, GRN, 3,
    )
    arrow(d, (744, 711), (856, 711), GRN, 6, 20)
    ctext(d, 800, 668, "one atomic", font("semibold", 14), GRN_D)
    ctext(d, 800, 736, "transaction", font("semibold", 14), GRN_D)

    img.save(path, "PNG", optimize=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    targets = [
        ("arch_dwellguard_command_center.png", render_architecture),
        ("multi_agent_mcp_flow.png", render_multi_agent_flow),
        ("closed_loop_gated_action.png", render_closed_loop),
    ]
    for name, fn in targets:
        path = OUT_DIR / name
        fn(path)
        print(f"[OK] {path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
