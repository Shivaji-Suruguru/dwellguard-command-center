#!/usr/bin/env python3
"""Grounding evaluation harness for the DwellGuard Recovery Desk.

Runs a small golden set of business questions in two modes:

  grounded   — the 4-agent Google ADK team wired to MCP Toolbox tools
  ungrounded — the same Gemini model answering from parametric memory only

Each answer is graded against deterministic keyword/regex groups in
`eval/golden_questions.jsonl`. The harness writes a JSON report under
`eval/results/` (gitignored) and prints a comparison table.

Examples:
    # Structural check only (no network, no model calls)
    python eval/run_eval.py --mode offline

    # Live comparison against Gemini Enterprise Agent Platform
    set GOOGLE_CLOUD_PROJECT=your-project-id
    python eval/run_eval.py --mode live --model gemini-3.8-flash
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_PATH = ROOT / "eval" / "golden_questions.jsonl"
RESULTS_DIR = ROOT / "eval" / "results"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def load_golden(path: Path = GOLDEN_PATH) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        item = json.loads(line)
        for field in ("id", "question", "required_groups"):
            if field not in item:
                raise ValueError(f"{path.name}:{lineno} missing field {field!r}")
        if not isinstance(item["required_groups"], list) or not item["required_groups"]:
            raise ValueError(f"{path.name}:{lineno} required_groups must be a non-empty list")
        items.append(item)
    return items


def grade(answer: str, required_groups: list[list[str]]) -> tuple[bool, list[int]]:
    """Returns (passed, failed_group_indices). Every group needs >= 1 match."""
    text = (answer or "").lower()
    failed: list[int] = []
    for idx, alternatives in enumerate(required_groups):
        if not any(re.search(alt.lower(), text) for alt in alternatives):
            failed.append(idx)
    return not failed, failed


# ---------------------------------------------------------------------------
# Offline mode — validate golden set + dataset facts, no model call
# ---------------------------------------------------------------------------

def run_offline() -> int:
    golden = load_golden()
    assert len(golden) >= 8, "Golden set should contain at least 8 questions"
    assert len({q["id"] for q in golden}) == len(golden), "Duplicate golden question ids"

    warnings: list[str] = []
    for q in golden:
        # An empty answer must fail every question (sanity check on the grader).
        ok, failed = grade("", q["required_groups"])
        if ok or len(failed) != len(q["required_groups"]):
            raise AssertionError(f"Grader sanity check failed for {q['id']}")

    facts_path = ROOT / "data" / "eval_facts.json"
    if facts_path.is_file():
        facts = json.loads(facts_path.read_text(encoding="utf-8"))
        print(f"[OK] Snapshot facts loaded: as_of={facts.get('as_of_date')}, "
              f"leakage=${facts.get('identified_leakage_usd'):,.2f}, "
              f"open cases={facts.get('kpis', {}).get('open_cases')}")
    else:
        warnings.append("data/eval_facts.json not found — run data/generate_dwellguard_data.py")

    print(f"[OK] Golden set loaded: {len(golden)} questions across "
          f"{len({q.get('topic') for q in golden})} topics; rubrics sane")
    for w in warnings:
        print(f"[WARN] {w}")
    print("Offline check complete. Run with --mode live to benchmark grounded vs ungrounded.")
    return 0


# ---------------------------------------------------------------------------
# Live mode
# ---------------------------------------------------------------------------

def run_grounded(golden: list[dict[str, Any]], model: str, timeout: float) -> list[dict[str, Any]]:
    # Imports happen lazily so offline mode needs zero third-party packages.
    from dwellguard_agent.agent import load_dotenv

    load_dotenv()
    from dwellguard_agent.runtime import AsyncAgentBridge

    bridge = AsyncAgentBridge()
    rows: list[dict[str, Any]] = []
    for q in golden:
        started = time.time()
        record: dict[str, Any] = {"id": q["id"], "mode": "grounded"}
        try:
            res = bridge.chat(q["question"], session_id=f"eval-{q['id']}-{int(started)}", timeout_sec=timeout)
            record["answer"] = res.reply
            record["agents"] = res.agents_invoked
            record["tools"] = [t.tool_name for t in res.tool_calls]
            record["layers"] = res.layers_activated
        except Exception as exc:  # keep the harness running if one question fails
            record["answer"] = ""
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["agents"] = []
            record["tools"] = []
        record["seconds"] = round(time.time() - started, 1)
        passed, failed = grade(record["answer"], q["required_groups"])
        record["passed"] = passed
        record["failed_groups"] = failed
        rows.append(record)
        print(f"  [grounded]   {q['id']} {'PASS' if passed else 'FAIL'} "
              f"({record['seconds']}s, tools={len(record['tools'])})")
    return rows


def run_ungrounded(golden: list[dict[str, Any]], model: str, project: str | None, location: str) -> list[dict[str, Any]]:
    import google.genai as genai
    from google.genai import types

    if project:
        os.environ["GOOGLE_CLOUD_PROJECT"] = project
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", location)

    client = genai.Client()
    system = (
        "You are a helpful business analyst. Answer the question concisely from your own "
        "knowledge. If you do not know exact figures, give your best estimate."
    )
    rows: list[dict[str, Any]] = []
    for q in golden:
        started = time.time()
        record: dict[str, Any] = {"id": q["id"], "mode": "ungrounded"}
        try:
            resp = client.models.generate_content(
                model=model,
                contents=q["question"],
                config=types.GenerateContentConfig(system_instruction=system, temperature=0.0),
            )
            record["answer"] = resp.text or ""
        except Exception as exc:
            record["answer"] = ""
            record["error"] = f"{type(exc).__name__}: {exc}"
        record["seconds"] = round(time.time() - started, 1)
        passed, failed = grade(record["answer"], q["required_groups"])
        record["passed"] = passed
        record["failed_groups"] = failed
        rows.append(record)
        print(f"  [ungrounded] {q['id']} {'PASS' if passed else 'FAIL'} ({record['seconds']}s)")
    return rows


def run_live(args: argparse.Namespace) -> int:
    os.environ["GEMINI_MODEL"] = args.model
    from dwellguard_agent.agent import load_dotenv

    load_dotenv()
    if args.project:
        os.environ["GOOGLE_CLOUD_PROJECT"] = args.project
        os.environ.setdefault("PROJECT_ID", args.project)
    if os.environ.get("PROJECT_ID") and not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        os.environ["GOOGLE_CLOUD_PROJECT"] = os.environ["PROJECT_ID"]
    if not os.environ.get("GOOGLE_CLOUD_PROJECT"):
        print("ERROR: set GOOGLE_CLOUD_PROJECT (or PROJECT_ID in .env) before running --mode live.")
        return 2

    golden = load_golden()
    if args.limit:
        golden = golden[: args.limit]
    print(f"Running {len(golden)} golden questions | model={args.model} | "
          f"project={os.environ.get('GOOGLE_CLOUD_PROJECT')} | location={os.environ.get('GOOGLE_CLOUD_LOCATION', 'global')}")

    print("\n1) Grounded: DwellGuard 4-agent ADK team + MCP Toolbox tools")
    grounded = run_grounded(golden, args.model, args.timeout)
    print("\n2) Ungrounded: same model, no tools, no context")
    ungrounded = run_ungrounded(golden, args.model, args.project, os.environ.get("GOOGLE_CLOUD_LOCATION", "global"))

    by_id = {q["id"]: q for q in golden}
    g_pass = sum(1 for r in grounded if r["passed"])
    u_pass = sum(1 for r in ungrounded if r["passed"])
    n = len(golden)

    print("\n" + "=" * 72)
    print(f"{'ID':<5}{'Topic':<20}{'Grounded':<11}{'Ungrounded':<11}")
    print("-" * 72)
    for g, u in zip(grounded, ungrounded):
        print(f"{g['id']:<5}{by_id[g['id']].get('topic', ''):<20}"
              f"{'PASS' if g['passed'] else 'FAIL':<11}{'PASS' if u['passed'] else 'FAIL':<11}")
    print("-" * 72)
    print(f"Grounded accuracy  : {g_pass}/{n} = {100.0 * g_pass / n:.1f}%")
    print(f"Ungrounded accuracy: {u_pass}/{n} = {100.0 * u_pass / n:.1f}%")
    grounded_tool_rate = sum(1 for r in grounded if r.get("tools")) / n
    print(f"Grounded answers that used >=1 live tool: {sum(1 for r in grounded if r.get('tools'))}/{n} "
          f"({100.0 * grounded_tool_rate:.0f}%)")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report = {
        "generated_at": stamp,
        "model": args.model,
        "project": os.environ.get("GOOGLE_CLOUD_PROJECT"),
        "location": os.environ.get("GOOGLE_CLOUD_LOCATION", "global"),
        "summary": {
            "questions": n,
            "grounded_pass": g_pass,
            "ungrounded_pass": u_pass,
            "grounded_accuracy_pct": round(100.0 * g_pass / n, 1),
            "ungrounded_accuracy_pct": round(100.0 * u_pass / n, 1),
            "grounded_tool_use_count": sum(1 for r in grounded if r.get("tools")),
        },
        "results": [
            {
                "id": q["id"],
                "topic": q.get("topic"),
                "question": q["question"],
                "notes": q.get("notes"),
                "grounded": g,
                "ungrounded": u,
            }
            for q, g, u in zip(golden, grounded, ungrounded)
        ],
    }
    out_path = RESULTS_DIR / f"eval_{stamp}.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (RESULTS_DIR / "latest.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nReport saved: {out_path.relative_to(ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="DwellGuard grounding evaluation harness")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--model", default=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"))
    parser.add_argument("--project", default=None, help="GCP project id (overrides env/.env)")
    parser.add_argument("--timeout", type=float, default=180.0, help="Per-question agent timeout (seconds)")
    parser.add_argument("--limit", type=int, default=0, help="Only run the first N questions (0 = all)")
    args = parser.parse_args()
    return run_offline() if args.mode == "offline" else run_live(args)


if __name__ == "__main__":
    sys.exit(main())
