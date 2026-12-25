#!/usr/bin/env python3
"""Zero-dependency automated validation suite for DwellGuard Command Center
(a Project 5 extension: Google ADK + MCP Toolbox for Databases on Cloud Run).

Checks:
  1. All Python modules compile via `ast.parse` and the Toolbox config renderer
     produces a ready-to-run `tools.yaml` with every `{{placeholder}}` resolved.
  2. `toolbox/tools.template.yaml` is schema-valid (multi-document YAML v1.19+):
     4 SQLite sources (3 read-only + 1 action source), 12 read-only tools with
     `annotations.readOnlyHint: true` and SELECT-only statements, exactly ONE
     write tool (`ops_file_dispute`) on the action source, and 4 least-privilege
     toolsets that map 1-to-1 to the 4 ADK agents and cover every tool.
  3. The deterministic synthetic dataset is internally consistent (invoices,
     contracts, recovery cases, immutable ledger, triggers, FTS5 policy index,
     CSVs and eval facts all agree on the snapshot numbers).
  4. Shell scripts pass `bash -n` when a POSIX bash is available (Windows WSL
     stubs are detected and structural checks are used instead) and every IAM
     binding uses `--condition=None`.
  5. Required docs, diagrams, skills, OKF context bundle, golden questions and
     official "Gemini Enterprise Agent Platform" branding (no retired brand
     names) are present.
  6. Strict zero-secret / zero-PII scan across repository files, plus (when a
     git repo exists) a check that `.env`, rendered configs, binaries, DBs and
     eval outputs are NOT tracked by git.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AS_OF = "2026-12-25"
TOL = 0.011

FORBIDDEN_PATTERNS = [
    (r"AIza[0-9A-Za-z\-_]{35}", "Google API key pattern detected"),
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "Private key block detected"),
    (r"ghp_[A-Za-z0-9]{36}", "GitHub personal access token detected"),
    (r"ya29\.[0-9A-Za-z\-_]+", "OAuth access token detected"),
    (r"\b[a-zA-Z0-9._%+-]+@google\.com\b", "Corporate email leaked"),
    (r"[A-Za-z]:\\Users\\", "Local Windows user path leaked"),
]


def _ro(db_path: Path) -> sqlite3.Connection:
    """Opens a SQLite database strictly read-only (safe while Toolbox is running)."""
    assert db_path.is_file(), f"Missing SQLite database: {db_path}"
    return sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)


def _scalar(con: sqlite3.Connection, sql: str, params: tuple = ()):
    row = con.execute(sql, params).fetchone()
    assert row is not None, f"Query returned no rows: {sql}"
    return row[0]


def _ensure_dataset() -> None:
    """Rebuilds the deterministic SQLite snapshot when DBs are absent (fresh clone)."""
    db_names = ("dwellguard_wh.db", "dwellguard_ops.db", "dwellguard_policy.db")
    if any(not (ROOT / "data" / name).is_file() for name in db_names):
        subprocess.run(
            [sys.executable, str(ROOT / "data" / "generate_dwellguard_data.py"), "--as-of", AS_OF],
            cwd=str(ROOT),
            check=True,
            capture_output=True,
            text=True,
        )


# ---------------------------------------------------------------------------
# 1. Source files & Toolbox YAML renderer
# ---------------------------------------------------------------------------

def check_source_files() -> None:
    py_files = [
        ROOT / "app" / "command_center.py",
        ROOT / "dwellguard_agent" / "__init__.py",
        ROOT / "dwellguard_agent" / "agent.py",
        ROOT / "dwellguard_agent" / "runtime.py",
        ROOT / "toolbox" / "render_tools_yaml.py",
        ROOT / "data" / "generate_dwellguard_data.py",
        ROOT / "eval" / "run_eval.py",
        ROOT / "docs" / "render_diagrams.py",
        Path(__file__).resolve(),
    ]
    for pf in py_files:
        assert pf.is_file(), f"Missing file: {pf.relative_to(ROOT)}"
        ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))

    with tempfile.TemporaryDirectory() as tmpdir:
        out_yaml = Path(tmpdir) / "tools.yaml"
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "toolbox" / "render_tools_yaml.py"),
                "--template",
                str(ROOT / "toolbox" / "tools.template.yaml"),
                "--output",
                str(out_yaml),
                "--data-dir",
                str(ROOT / "data"),
            ],
            capture_output=True,
            text=True,
            check=True,
            cwd=str(ROOT),
        )
        rendered = out_yaml.read_text(encoding="utf-8")
        assert "{{" not in rendered, "Unresolved {{placeholder}} remained in rendered tools.yaml"
        assert "dwellguard_policy.db" in rendered and "dwellguard_ops.db" in rendered
        assert "/data/" in rendered.replace("\\", "/"), "Rendered data directory was not resolved"

    print(f"[PASS] Source modules AST-parsed ({len(py_files)} files) and tools.yaml renderer verified")


# ---------------------------------------------------------------------------
# 2. MCP Toolbox template: sources, read-only annotations, single gated write
# ---------------------------------------------------------------------------

EXPECTED_SOURCES = {
    "policy-source",
    "warehouse-source",
    "ops-readonly-source",
    "ops-action-source",
}
EXPECTED_TOOLSETS = {
    "policy_guardian_toolset",
    "leakage_analyst_toolset",
    "evidence_auditor_toolset",
    "recovery_ops_action_toolset",
}
READ_ONLY_SOURCES = EXPECTED_SOURCES - {"ops-action-source"}
WRITE_TOOL = "ops_file_dispute"
WRITE_KEYWORDS = re.compile(r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|PRAGMA)\b", re.IGNORECASE)


def check_toolbox_yaml() -> None:
    tpl_path = ROOT / "toolbox" / "tools.template.yaml"
    assert tpl_path.is_file(), "Missing toolbox/tools.template.yaml"
    raw = tpl_path.read_text(encoding="utf-8")

    try:
        import yaml  # type: ignore
    except ImportError:
        for token in (
            "kind: source",
            "type: sqlite",
            "readOnlyHint: true",
            WRITE_TOOL,
            "kind: toolset",
            *sorted(EXPECTED_SOURCES),
            *sorted(EXPECTED_TOOLSETS),
        ):
            assert token in raw, f"Missing expected MCP Toolbox token: {token}"
        assert "snippet(policy_search_idx" in raw
        print("[PASS] MCP Toolbox YAML structural checks passed (PyYAML not installed)")
        return

    docs = [d for d in yaml.safe_load_all(raw) if d is not None]
    sources = {d["name"]: d for d in docs if d.get("kind") == "source"}
    tools = {d["name"]: d for d in docs if d.get("kind") == "tool"}
    toolsets = {d["name"]: d for d in docs if d.get("kind") == "toolset"}

    # --- Sources -----------------------------------------------------------
    assert set(sources) == EXPECTED_SOURCES, f"Unexpected sources: {sorted(sources)}"
    for name, src in sources.items():
        assert src.get("type") == "sqlite", f"{name}: expected type: sqlite"
        db_rel = Path(str(src.get("database", "")).replace("{{DATA_DIR}}/", ""))
        assert (ROOT / "data" / db_rel.name).is_file(), f"{name}: database file missing ({db_rel.name})"
    assert sources["ops-readonly-source"]["database"] == sources["ops-action-source"]["database"], (
        "Read-only and action sources must target the same ops database"
    )

    # --- Tools: 12 read-only + 1 gated write ------------------------------
    assert len(tools) == 13, f"Expected 13 tools, found {len(tools)}"
    assert WRITE_TOOL in tools, "Missing the single gated write tool"
    write_tools = []
    for tname, tdoc in tools.items():
        assert tdoc.get("type") == "sqlite-sql", f"{tname}: expected type: sqlite-sql"
        assert tdoc.get("source") in sources, f"{tname}: unknown source {tdoc.get('source')}"
        statement = str(tdoc.get("statement", "")).strip()
        assert statement, f"{tname}: empty SQL statement"
        ann = tdoc.get("annotations") or {}
        if tname == WRITE_TOOL:
            write_tools.append(tname)
            assert tdoc["source"] == "ops-action-source", "The write tool must live on ops-action-source"
            assert ann.get("readOnlyHint") is False, "ops_file_dispute must set annotations.readOnlyHint: false"
            assert "INSERT INTO recovery_actions" in statement, "Write tool must append to recovery_actions"
            assert "case_status = 'AT_RISK'" in statement and "evidence_status = 'READY'" in statement, (
                "Write tool must guard on AT_RISK + READY evidence inside the SQL"
            )
            assert "RETURNING" in statement, "Write tool must return the inserted ledger row"
        else:
            assert tdoc["source"] in READ_ONLY_SOURCES, f"{tname}: non-action source must be read-only"
            assert ann.get("readOnlyHint") is True, f"{tname}: missing annotations.readOnlyHint: true"
            assert not WRITE_KEYWORDS.search(statement), f"{tname}: read-only tool contains a write keyword"
            assert re.match(r"^(SELECT|WITH)\b", statement, re.IGNORECASE), (
                f"{tname}: read-only statement must start with SELECT or WITH"
            )
        if tname == "policy_search":
            assert "policy_search_idx MATCH" in statement, "policy_search must use the FTS5 index"
            assert "snippet(policy_search_idx" in statement, "policy_search must return an FTS snippet"
        if tname == "ops_list_open_cases":
            assert "case_status = 'AT_RISK'" in statement

    assert write_tools == [WRITE_TOOL], f"Exactly one write tool allowed, found: {write_tools}"

    # --- Toolsets: least-privilege mapping --------------------------------
    assert set(toolsets) == EXPECTED_TOOLSETS, f"Unexpected toolsets: {sorted(toolsets)}"
    for ts_name, ts_doc in toolsets.items():
        refs = ts_doc.get("tools") or []
        assert refs, f"Toolset {ts_name} is empty"
        for ref in refs:
            assert ref in tools, f"Toolset {ts_name} references unknown tool {ref}"
    assert toolsets["recovery_ops_action_toolset"]["tools"] == [WRITE_TOOL], (
        "recovery_ops_action_toolset must contain ONLY the gated write tool"
    )
    covered = {t for ts in toolsets.values() for t in (ts.get("tools") or [])}
    assert covered == set(tools), f"Tools not mapped to any toolset: {sorted(set(tools) - covered)}"
    for ts_name in ("policy_guardian_toolset", "leakage_analyst_toolset", "evidence_auditor_toolset"):
        assert WRITE_TOOL not in toolsets[ts_name]["tools"], f"{ts_name} must never expose the write tool"

    print(
        f"[PASS] MCP Toolbox YAML verified ({len(sources)} SQLite sources, {len(tools)} tools = "
        f"12 read-only + 1 gated write, {len(toolsets)} least-privilege toolsets)"
    )


# ---------------------------------------------------------------------------
# 3. Dataset integrity & snapshot facts
# ---------------------------------------------------------------------------

def check_dataset() -> None:
    _ensure_dataset()
    wh = _ro(ROOT / "data" / "dwellguard_wh.db")
    ops = _ro(ROOT / "data" / "dwellguard_ops.db")
    pol = _ro(ROOT / "data" / "dwellguard_policy.db")
    try:
        # --- Warehouse -----------------------------------------------------
        n_inv = _scalar(wh, "SELECT COUNT(*) FROM invoices")
        billed = _scalar(wh, "SELECT ROUND(SUM(billed_amount_usd), 2) FROM invoices")
        leakage = _scalar(wh, "SELECT ROUND(SUM(overcharge_usd), 2) FROM invoices")
        assert n_inv == 1434, f"Expected 1,434 invoices, found {n_inv}"
        assert abs(billed - 2396380.53) < TOL, f"Billed total drifted: {billed}"
        assert abs(leakage - 209090.53) < TOL, f"Identified leakage drifted: {leakage}"
        assert round(100.0 * leakage / billed, 2) == 8.73
        assert _scalar(wh, "SELECT COUNT(*) FROM invoices WHERE overcharge_usd < 0") == 0
        assert _scalar(wh, "SELECT COUNT(*) FROM containers") == 1400
        assert _scalar(wh, "SELECT COUNT(*) FROM carriers") == 4
        assert _scalar(wh, "SELECT COUNT(*) FROM carrier_contracts") == 4

        contracts = {
            row[0]: row[1:]
            for row in wh.execute(
                "SELECT c.carrier_name, ct.free_days_demurrage, ct.free_days_detention, ct.holiday_excluded "
                "FROM carrier_contracts ct JOIN carriers c ON c.carrier_id = ct.carrier_id"
            )
        }
        assert contracts["Oceanic Line"] == (4, 5, 1)
        assert contracts["Pacifica Container Line"] == (5, 7, 0)
        assert contracts["Nordsee Lines"] == (3, 4, 0)
        assert contracts["Atlas Maritime"] == (4, 6, 1)
        assert contracts["Pacifica Container Line"][2] == 0, "Pacifica must bill calendar days"

        top_region = wh.execute(
            "SELECT c.region, ROUND(SUM(i.overcharge_usd), 2) AS leaked FROM invoices i "
            "JOIN containers c ON c.container_id = i.container_id GROUP BY c.region ORDER BY leaked DESC LIMIT 1"
        ).fetchone()
        assert top_region == ("APAC", 90874.37), f"Top region drifted: {top_region}"

        top_carrier = wh.execute(
            "SELECT carrier_name, ROUND(SUM(overcharge_usd), 2) AS leaked FROM invoices "
            "GROUP BY carrier_name ORDER BY leaked DESC LIMIT 1"
        ).fetchone()
        assert top_carrier == ("Pacifica Container Line", 63176.65), f"Top carrier drifted: {top_carrier}"

        top_issue = wh.execute(
            "SELECT issue_type, ROUND(SUM(overcharge_usd), 2) AS leaked FROM invoices "
            "WHERE issue_type <> 'CLEAN' GROUP BY issue_type ORDER BY leaked DESC LIMIT 1"
        ).fetchone()
        assert top_issue == ("DUPLICATE_CHARGE", 71895.0), f"Top issue drifted: {top_issue}"

        # --- Recovery Ops --------------------------------------------------
        meta = dict(ops.execute("SELECT key, value FROM ops_meta").fetchall())
        assert meta.get("as_of_date") == AS_OF, f"Snapshot date drifted: {meta.get('as_of_date')}"
        assert meta.get("currency") == "USD"

        triggers = {r[0] for r in ops.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")}
        assert {"trg_recovery_actions_guard", "trg_recovery_actions_apply"} <= triggers, (
            f"Missing SQLite guard triggers: {triggers}"
        )

        statuses = dict(ops.execute("SELECT case_status, COUNT(*) FROM recovery_cases GROUP BY case_status"))
        assert statuses == {"AT_RISK": 18, "EXPIRED": 59, "FILED": 33, "RECOVERED": 65}, (
            f"Case status counts drifted: {statuses}"
        )

        over_400 = _scalar(wh, "SELECT COUNT(*) FROM invoices WHERE overcharge_usd >= 400")
        total_cases = _scalar(ops, "SELECT COUNT(*) FROM recovery_cases")
        assert over_400 == total_cases == 175, (
            f"Every invoice >= $400 must open one case (invoices={over_400}, cases={total_cases})"
        )

        open_row = ops.execute(
            "SELECT COUNT(*), ROUND(SUM(expected_recovery_usd), 2) FROM recovery_cases WHERE case_status = 'AT_RISK'"
        ).fetchone()
        assert open_row == (18, 27139.45), f"Open recoverable figures drifted: {open_row}"
        crit_row = ops.execute(
            "SELECT COUNT(*), ROUND(SUM(expected_recovery_usd), 2) FROM recovery_cases "
            "WHERE case_status = 'AT_RISK' "
            "AND julianday(deadline_date) - julianday((SELECT value FROM ops_meta WHERE key = 'as_of_date')) BETWEEN 0 AND 7"
        ).fetchone()
        assert crit_row == (6, 11159.45), f"Deadline-critical figures drifted: {crit_row}"
        assert _scalar(
            ops, "SELECT COUNT(*) FROM recovery_cases WHERE case_status = 'AT_RISK' AND evidence_status <> 'READY'"
        ) == 0

        ledger_n = _scalar(ops, "SELECT COUNT(*) FROM recovery_actions")
        ledger_sum = _scalar(ops, "SELECT ROUND(SUM(recovery_amount_usd), 2) FROM recovery_actions")
        assert (ledger_n, ledger_sum) == (98, 106107.05), f"Ledger drifted: {(ledger_n, ledger_sum)}"
        closed_sum = _scalar(
            ops,
            "SELECT ROUND(SUM(expected_recovery_usd), 2) FROM recovery_cases "
            "WHERE case_status IN ('FILED', 'RECOVERED')",
        )
        assert abs(closed_sum - ledger_sum) < TOL, (
            f"Ledger sum ({ledger_sum}) must equal FILED + RECOVERED case expectations ({closed_sum})"
        )

        first_case = ops.execute(
            "SELECT case_id, carrier_name, region, issue_type, expected_recovery_usd, deadline_date, policy_ref "
            "FROM recovery_cases WHERE case_status = 'AT_RISK' ORDER BY deadline_date ASC, case_id ASC LIMIT 1"
        ).fetchone()
        assert first_case == (
            "RCO-2026-0090", "Pacifica Container Line", "APAC",
            "FREE_TIME_NOT_APPLIED", 1155.0, "2026-12-26", "DMG-RULE-04",
        ), f"First open case drifted: {first_case}"

        # --- Policy Context Set (FTS5) -------------------------------------
        assert _scalar(pol, "SELECT COUNT(*) FROM policy_docs") == 10
        assert _scalar(pol, "SELECT COUNT(*) FROM policy_chunks") == 30
        assert _scalar(pol, "SELECT COUNT(DISTINCT policy_ref) FROM policy_chunks") == 10
        hits = pol.execute(
            "SELECT policy_ref, snippet(policy_search_idx, 3, '[', ']', '…', 28) "
            "FROM policy_search_idx WHERE policy_search_idx MATCH 'holiday exclusion' ORDER BY rank LIMIT 5"
        ).fetchall()
        assert hits, "FTS5 policy search returned no rows for 'holiday exclusion'"
        refs = {r[0] for r in pol.execute("SELECT DISTINCT policy_ref FROM policy_chunks")}
        assert "DMG-RULE-04" in refs and "DMG-RULE-07" in refs and "DMG-WAIVER-02" in refs
    finally:
        wh.close()
        ops.close()
        pol.close()

    # --- CSVs & eval facts --------------------------------------------------
    csv_names = {
        "invoices.csv", "containers.csv", "carrier_contracts.csv", "carriers.csv",
        "recovery_cases.csv", "recovery_actions.csv",
    }
    csv_dir = ROOT / "data" / "csv"
    present = {p.name for p in csv_dir.glob("*.csv")}
    assert csv_names <= present, f"Missing CSV exports: {sorted(csv_names - present)}"
    for name in csv_names:
        lines = (csv_dir / name).read_text(encoding="utf-8").splitlines()
        assert len(lines) > 1, f"{name} has no data rows"

    summary = json.loads((ROOT / "data" / "dataset_summary.json").read_text(encoding="utf-8"))
    facts = json.loads((ROOT / "data" / "eval_facts.json").read_text(encoding="utf-8"))
    assert summary["as_of_date"] == facts["as_of_date"] == AS_OF
    assert summary["kpis"]["open_cases"] == 18
    assert abs(summary["identified_leakage_usd"] - facts["identified_leakage_usd"]) < TOL
    assert abs(summary["kpis"]["recovery_secured_usd"] - facts["kpis"]["recovery_secured_usd"]) < TOL

    print(
        "[PASS] Dataset integrity verified (1,434 invoices · $2,396,380.53 billed · "
        "$209,090.53 leakage · 175 cases · 98 ledger rows · triggers + FTS5 + CSVs)"
    )


# ---------------------------------------------------------------------------
# 4. Shell scripts & Dockerfile
# ---------------------------------------------------------------------------

def _posix_bash_available() -> bool:
    bash = shutil.which("bash")
    if not bash:
        return False
    try:
        probe = subprocess.run([bash, "-c", "exit 0"], capture_output=True, timeout=15)
        return probe.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_shell_and_docker() -> None:
    sh_files = [ROOT / "entrypoint.sh", *sorted((ROOT / "infra").glob("*.sh"))]
    assert len(sh_files) == 5, f"Expected 5 shell scripts (entrypoint + 4 infra), found {len(sh_files)}"
    bash_ok = _posix_bash_available()
    for sf in sh_files:
        assert sf.is_file() and sf.stat().st_size > 0, f"Missing shell script: {sf.name}"
        txt = sf.read_text(encoding="utf-8")
        assert txt.startswith("#!/usr/bin/env bash"), f"{sf.name}: missing bash shebang"
        assert "set -euo pipefail" in txt, f"{sf.name}: missing strict mode"
        if "add-iam-policy-binding" in txt:
            assert "--condition=None" in txt, f"{sf.name}: IAM binding missing --condition=None"
        if bash_ok:
            proc = subprocess.run(["bash", "-n", str(sf)], capture_output=True, text=True)
            assert proc.returncode == 0, f"{sf.name}: bash -n failed: {proc.stderr}"

    entrypoint = (ROOT / "entrypoint.sh").read_text(encoding="utf-8")
    assert "render_tools_yaml.py" in entrypoint and "--address 127.0.0.1 --port 5000" in entrypoint, (
        "entrypoint.sh must render tools.yaml and bind MCP Toolbox to loopback only"
    )
    assert "streamlit run" in entrypoint and "${PORT:-8080}" in entrypoint

    local_sh = (ROOT / "infra" / "02_run_local.sh").read_text(encoding="utf-8")
    assert "generate_dwellguard_data.py" in local_sh, "Local launcher must generate the dataset when missing"
    assert "toolbox" in local_sh and "streamlit" in local_sh

    deploy_sh = (ROOT / "infra" / "03_deploy_cloud_run.sh").read_text(encoding="utf-8")
    for token in (
        "roles/aiplatform.user",
        "roles/serviceusage.serviceUsageConsumer",
        "roles/logging.logWriter",
        "--allow-unauthenticated",
        "GOOGLE_GENAI_USE_VERTEXAI=TRUE",
        "GEMINI_MODEL=",
        "TOOLBOX_URL=http://127.0.0.1:5000",
        "DWELLGUARD_DATA_DIR=/app/data",
    ):
        assert token in deploy_sh, f"Cloud Run deploy script missing expected token: {token}"

    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    for token in (
        "mcp-toolbox-for-databases",
        "COPY app /app/app",
        "COPY dwellguard_agent /app/dwellguard_agent",
        "COPY toolbox /app/toolbox",
        "COPY data /app/data",
        "COPY policy /app/policy",
        "COPY .streamlit /app/.streamlit",
        "generate_dwellguard_data.py --as-of 2026-12-25",
        "ENTRYPOINT [\"/app/entrypoint.sh\"]",
    ):
        assert token in dockerfile, f"Dockerfile missing expected instruction: {token}"

    # Light theme config + chat/widget contrast overrides must stay in place,
    # otherwise dark browser preferences make the chat and inputs unreadable.
    theme_cfg = ROOT / ".streamlit" / "config.toml"
    assert theme_cfg.is_file(), "Missing .streamlit/config.toml (pins the light Google theme)"
    theme_txt = theme_cfg.read_text(encoding="utf-8")
    for token in ('base = "light"', 'primaryColor = "#1A73E8"', 'backgroundColor = "#FFFFFF"', 'textColor = "#202124"'):
        assert token in theme_txt, f".streamlit/config.toml missing theme token: {token}"
    app_css = (ROOT / "app" / "command_center.py").read_text(encoding="utf-8")
    for token in (
        '[data-testid="stChatMessageContent"]',
        '[data-testid="stChatInput"]',
        '[data-baseweb="select"]',
        '[data-testid="stExpander"]',
        ".stApp code",
    ):
        assert token in app_css, f"app/command_center.py missing readability override: {token}"

    dockerfile_lines = [ln.strip() for ln in dockerfile.splitlines()]
    copy_policy = dockerfile_lines.index("COPY policy /app/policy")
    gen_cmd = next(
        i for i, ln in enumerate(dockerfile_lines) if "generate_dwellguard_data.py --as-of 2026-12-25" in ln
    )
    assert dockerfile_lines[copy_policy].startswith("COPY ") and gen_cmd > copy_policy, (
        "Dataset generator must run in the image AFTER policy/ and data/ are copied"
    )

    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")
    for token in (".env", ".venv", "eval", "tests", "data/*.db", "data/csv"):
        assert token in dockerignore, f".dockerignore should exclude {token}"

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for token in ("data/*.db", "data/csv/"):
        assert token in gitignore, f".gitignore should exclude generated dataset artifacts: {token}"

    mode = "bash -n clean" if bash_ok else "POSIX bash unavailable on this host; structural checks used"
    print(f"[PASS] Shell scripts ({len(sh_files)}; {mode}; --condition=None IAM) & Dockerfile verified")


# ---------------------------------------------------------------------------
# 5. Docs, diagrams, skills, OKF bundle, golden set & branding
# ---------------------------------------------------------------------------

def check_docs_and_branding() -> None:
    required = [
        "README.md",
        "AGENTS.md",
        "LICENSE",
        ".gitignore",
        ".dockerignore",
        ".gcloudignore",
        ".env.example",
        "requirements.txt",
        "Dockerfile",
        "entrypoint.sh",
        "docs/BLOG_POST.md",
        "docs/IMPLEMENTATION_GUIDE.md",
        "docs/render_diagrams.py",
        "docs/images/arch_dwellguard_command_center.png",
        "docs/images/multi_agent_mcp_flow.png",
        "docs/images/closed_loop_gated_action.png",
        ".agents/skills/dwellguard-recovery-lab/SKILL.md",
        ".agents/skills/dwellguard-recovery-lab/references/troubleshooting.md",
        "skills/byod-leakage-recovery-agent/SKILL.md",
        "okf_bundle/agents.md",
        "okf_bundle/assets.md",
        "okf_bundle/documents.md",
        "eval/golden_questions.jsonl",
        "eval/run_eval.py",
        "data/generate_dwellguard_data.py",
        "data/dataset_summary.json",
        "data/eval_facts.json",
    ]
    for rel in required:
        p = ROOT / rel
        assert p.is_file() and p.stat().st_size > 0, f"Missing or empty asset: {rel}"

    live_report = ROOT / "eval" / "results" / "latest.json"
    if live_report.is_file():
        assert live_report.stat().st_size > 0, "eval/results/latest.json is empty"
        json.loads(live_report.read_text(encoding="utf-8"))

    assert len(list((ROOT / "policy").glob("*.md"))) == 10, "Expected 10 policy markdown documents"
    okf_docs = list((ROOT / "okf_bundle").rglob("*.md"))
    assert len(okf_docs) >= 25, f"OKF bundle looks incomplete ({len(okf_docs)} markdown docs)"
    for table_doc in (
        "assets/sqlite/dwellguard_wh/invoices.md",
        "assets/sqlite/dwellguard_wh/containers.md",
        "assets/sqlite/dwellguard_wh/carrier_contracts.md",
        "assets/sqlite/dwellguard_wh/carriers.md",
        "assets/sqlite/dwellguard_ops/recovery_cases.md",
        "assets/sqlite/dwellguard_ops/recovery_actions.md",
        "assets/sqlite/dwellguard_ops/ops_meta.md",
        "assets/sqlite/dwellguard_policy/policy_chunks.md",
        "documents/concepts/demurrage-and-detention.md",
        "documents/concepts/free-time.md",
        "documents/concepts/leakage-rate.md",
        "documents/policies/dispute-filing-procedure.md",
    ):
        assert (ROOT / "okf_bundle" / table_doc).is_file(), f"Missing OKF doc: {table_doc}"

    branding_docs = [
        "README.md",
        "docs/BLOG_POST.md",
        "docs/IMPLEMENTATION_GUIDE.md",
        ".agents/skills/dwellguard-recovery-lab/SKILL.md",
        "skills/byod-leakage-recovery-agent/SKILL.md",
    ]
    for rel in branding_docs:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "Gemini Enterprise Agent Platform" in text, (
            f"{rel} must reference Gemini Enterprise Agent Platform"
        )
        assert "Vertex AI" not in text, f"{rel} contains retired 'Vertex AI' brand text"
        assert "Looker" not in text, f"{rel} should not mention Looker"
        assert "Skill Ville" in text or "SkillVille" in text, f"{rel} should frame the Skill Ville challenge submission"

    skill_txt = (ROOT / ".agents/skills/dwellguard-recovery-lab/SKILL.md").read_text(encoding="utf-8")
    assert "name: dwellguard-recovery-lab" in skill_txt
    for stage in ("Stage 0", "Stage 1", "Stage 2", "Stage 3", "Stage 4", "Stage 5"):
        assert stage in skill_txt, f"Guided lab skill missing {stage}"
    for gate in ("Gate:",):
        assert skill_txt.count(gate) >= 5, "Guided lab skill should keep stage-by-stage Gate prompts"
    assert "Stage 0" in skill_txt and "99_cleanup.sh" in skill_txt

    troubleshooting = (ROOT / ".agents/skills/dwellguard-recovery-lab/references/troubleshooting.md").read_text(
        encoding="utf-8"
    )
    for topic in ("No module named 'dwellguard_agent'", "WinError 32", "404 NOT_FOUND", "Duplicate tool name"):
        assert topic in troubleshooting, f"Troubleshooting reference missing known issue: {topic}"

    standalone = (ROOT / "skills/byod-leakage-recovery-agent/SKILL.md").read_text(encoding="utf-8")
    assert "name: byod-leakage-recovery-agent" in standalone
    for token in ("Gemini Enterprise Agent Platform", "MCP Toolbox", "readOnlyHint", "gated", "CHECKPOINT"):
        assert token in standalone, f"Standalone skill missing required guidance: {token}"

    # --- Golden questions set -----------------------------------------------
    golden_lines = [
        ln for ln in (ROOT / "eval" / "golden_questions.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()
    ]
    assert len(golden_lines) >= 10, f"Expected at least 10 golden questions, found {len(golden_lines)}"
    seen_ids: set[str] = set()
    for i, line in enumerate(golden_lines, start=1):
        item = json.loads(line)
        for field in ("id", "topic", "question", "required_groups", "notes"):
            assert field in item and item[field], f"golden_questions.jsonl:{i} missing {field}"
        assert item["id"] not in seen_ids, f"Duplicate golden id {item['id']}"
        seen_ids.add(item["id"])
        for group in item["required_groups"]:
            assert isinstance(group, list) and group, f"{item['id']}: empty required group"
            for pattern in group:
                re.compile(pattern)

    blog = (ROOT / "docs" / "BLOG_POST.md").read_text(encoding="utf-8")
    blog_norm = blog.replace("\\", "/")
    assert (
        "images/arch_dwellguard_command_center.png" in blog_norm
        or "docs/images/arch_dwellguard_command_center.png" in blog_norm
    ), "Blog post should embed the architecture diagram"
    assert (
        "images/multi_agent_mcp_flow.png" in blog_norm
        or "docs/images/multi_agent_mcp_flow.png" in blog_norm
    ), "Blog post should embed the multi-agent flow diagram"
    assert (
        "images/closed_loop_gated_action.png" in blog_norm
        or "docs/images/closed_loop_gated_action.png" in blog_norm
    ), "Blog post should embed the closed-loop diagram"
    for ref in ("DMG-POL-2026-01", "DMG-RULE-04", "DMG-RULE-07", "DMG-RULE-11", "ops_file_dispute", "RCO-2026-0090"):
        assert ref in blog, f"Blog post should reference {ref}"
    assert "eval/results/latest.json" in blog or "Grounded accuracy" in blog, (
        "Blog post should report the live evaluation numbers"
    )

    print(
        f"[PASS] Docs, {len(required)} required assets, 3 Google-colored diagrams, OKF bundle "
        f"({len(okf_docs)} docs), golden set ({len(golden_lines)} questions), lab + standalone skills & "
        "branding verified"
    )


# ---------------------------------------------------------------------------
# 6. Zero-secret scan & git hygiene
# ---------------------------------------------------------------------------

def _skip_in_scan(rel: Path) -> bool:
    parts = rel.parts
    if not parts:
        return True
    if parts[0] in {".git", ".venv", "venv", ".pytest_cache", ".adk"}:
        return True
    if "__pycache__" in parts:
        return True
    if parts[:2] == ("eval", "results"):
        return True
    if rel.name in {".env", "tools.yaml", "toolbox.exe", "install.log"}:
        return True
    if rel.name.startswith(".env.") and rel.name != ".env.example":
        return True
    if rel.suffix.lower() in {".png", ".jpg", ".jpeg", ".db", ".exe", ".pyc", ".log", ".csv"}:
        return True
    return False


def check_zero_secrets() -> None:
    self_path = Path(__file__).resolve()
    scanned = 0
    for fpath in sorted(ROOT.rglob("*")):
        if not fpath.is_file() or fpath.resolve() == self_path:
            continue
        rel = fpath.relative_to(ROOT)
        if _skip_in_scan(rel):
            continue
        scanned += 1
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        for pat, msg in FORBIDDEN_PATTERNS:
            if re.search(pat, text):
                raise AssertionError(f"{rel.as_posix()}: {msg}")

    # If a git repo exists, make sure secrets/datasets/binaries are not tracked.
    if (ROOT / ".git").exists() and shutil.which("git"):
        out = subprocess.run(
            ["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, check=True
        ).stdout.splitlines()
        forbidden_tracked = (".env", "toolbox/tools.yaml", "toolbox/toolbox.exe", "install.log")
        for tracked in out:
            assert tracked not in forbidden_tracked, f"Secret/build artifact is tracked by git: {tracked}"
            assert not tracked.endswith(".db"), f"Database file is tracked by git: {tracked}"
            assert not tracked.startswith("eval/results/"), f"Eval output is tracked by git: {tracked}"
            assert not tracked.startswith(".venv/"), f"Virtualenv is tracked by git: {tracked}"
        ignore_probe = subprocess.run(
            ["git", "check-ignore", "-q", "--no-index", ".env"], cwd=str(ROOT)
        )
        assert ignore_probe.returncode == 0, ".env must be gitignored"

    print(f"[PASS] Zero-secret / zero-PII scan passed across {scanned} repository files")


def main() -> None:
    _ensure_dataset()
    check_source_files()
    check_toolbox_yaml()
    check_dataset()
    check_shell_and_docker()
    check_docs_and_branding()
    check_zero_secrets()
    print("\nALL DWELLGUARD COMMAND CENTER VALIDATION CHECKS PASSED!")


if __name__ == "__main__":
    main()
