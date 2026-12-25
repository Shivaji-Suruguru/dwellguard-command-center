#!/usr/bin/env python3
"""DwellGuard synthetic dataset generator — zero third-party dependencies.

Builds a deterministic, realistic ocean-freight Demurrage & Detention (D&D)
invoice audit and recovery dataset for 2026:

  * dwellguard_wh.db      — warehouse (analytics) layer: carriers, contracts,
                            containers, invoices with overcharge diagnostics
  * dwellguard_ops.db     — operational recovery layer: cases, gated actions,
                            audit ledger, guard triggers, snapshot metadata
  * dwellguard_policy.db  — governed policy context: policy docs + FTS5 index
                            built from `policy/*.md` (the source of truth)
  * csv/*.csv             — portable exports of every warehouse/ops table
  * eval_facts.json       — deterministic ground-truth facts for the eval harness

Usage:
    python3 data/generate_dwellguard_data.py [--as-of YYYY-MM-DD] [--out-dir DIR]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261225

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------
CARRIERS = [
    {"carrier_id": "CAR-OCNL", "carrier_name": "Oceanic Line", "scac": "OCNL", "headquarters": "Singapore"},
    {"carrier_id": "CAR-PCL", "carrier_name": "Pacifica Container Line", "scac": "PCLU", "headquarters": "Long Beach, CA"},
    {"carrier_id": "CAR-NORD", "carrier_name": "Nordsee Lines", "scac": "NRDL", "headquarters": "Hamburg, Germany"},
    {"carrier_id": "CAR-ATLS", "carrier_name": "Atlas Maritime", "scac": "ATLM", "headquarters": "Rotterdam, Netherlands"},
]

# Carrier contract terms (effective 2026-01-01)
CONTRACTS = {
    "CAR-OCNL": {
        "contract_ref": "DMG-CTR-2026-OCNL",
        "free_days_demurrage": 4,
        "free_days_detention": 5,
        "demurrage_rate_usd": 185.0,
        "detention_rate_usd": 145.0,
        "rate_cap_demurrage_usd": 185.0,
        "rate_cap_detention_usd": 145.0,
        "dispute_window_days": 60,
        "holiday_excluded": 1,
    },
    "CAR-PCL": {
        "contract_ref": "DMG-CTR-2026-PCL",
        "free_days_demurrage": 5,
        "free_days_detention": 7,
        "demurrage_rate_usd": 210.0,
        "detention_rate_usd": 165.0,
        "rate_cap_demurrage_usd": 210.0,
        "rate_cap_detention_usd": 165.0,
        "dispute_window_days": 90,
        "holiday_excluded": 0,
    },
    "CAR-NORD": {
        "contract_ref": "DMG-CTR-2026-NORD",
        "free_days_demurrage": 3,
        "free_days_detention": 4,
        "demurrage_rate_usd": 195.0,
        "detention_rate_usd": 150.0,
        "rate_cap_demurrage_usd": 195.0,
        "rate_cap_detention_usd": 150.0,
        "dispute_window_days": 45,
        "holiday_excluded": 0,
    },
    "CAR-ATLS": {
        "contract_ref": "DMG-CTR-2026-ATLS",
        "free_days_demurrage": 4,
        "free_days_detention": 6,
        "demurrage_rate_usd": 175.0,
        "detention_rate_usd": 135.0,
        "rate_cap_demurrage_usd": 175.0,
        "rate_cap_detention_usd": 135.0,
        "dispute_window_days": 75,
        "holiday_excluded": 1,
    },
}

# Carrier -> ports they actually serve
CARRIER_PORTS = {
    "CAR-OCNL": ["USLAX", "SGSIN"],
    "CAR-PCL": ["USLAX", "SGSIN"],
    "CAR-NORD": ["NLRTM", "DEHAM"],
    "CAR-ATLS": ["NLRTM", "INNSA", "SGSIN"],
}

PORTS = {
    "USLAX": {"port_name": "Port of Los Angeles", "region": "North America"},
    "NLRTM": {"port_name": "Port of Rotterdam", "region": "Europe"},
    "DEHAM": {"port_name": "Port of Hamburg", "region": "Europe"},
    "SGSIN": {"port_name": "Port of Singapore", "region": "APAC"},
    "INNSA": {"port_name": "Nhava Sheva (JNPT)", "region": "APAC"},
}

BUSINESS_UNITS = {
    "Home & Living": ["Textiles", "Furniture Covers", "Lighting", "Storage & Organization"],
    "Kitchen & Dining": ["Cookware", "Tableware", "Drinkware", "Small Appliances"],
    "Outdoor & Garden": ["Patio Furniture", "Garden Tools", "Grills & Accessories"],
    "Pet Supplies": ["Pet Beds", "Feeders", "Travel Carriers"],
}

CONTAINER_TYPES = [("40HC", 0.60), ("20GP", 0.25), ("40GP", 0.15)]

ISSUE_TYPES = {
    "FREE_TIME_NOT_APPLIED": {
        "basis_code": "BASIS-FREETIME",
        "policy_ref": "DMG-RULE-04",
        "recommended_action": "FILE_DISPUTE_FREE_TIME",
        "weight": 0.16,
    },
    "HOLIDAY_WEEKEND_COUNTED": {
        "basis_code": "BASIS-HOLIDAY",
        "policy_ref": "DMG-RULE-07",
        "recommended_action": "DISPUTE_HOLIDAY_EXCLUSION",
        "weight": 0.08,
    },
    "PORT_CLOSURE_WAIVER": {
        "basis_code": "BASIS-WAIVER",
        "policy_ref": "DMG-WAIVER-02",
        "recommended_action": "CLAIM_PORT_CLOSURE_WAIVER",
        "weight": 0.12,
    },
    "DETENTION_STARTS_EARLY": {
        "basis_code": "BASIS-DETENTION",
        "policy_ref": "DMG-RULE-05",
        "recommended_action": "DISPUTE_DETENTION_CLOCK",
        "weight": 0.16,
    },
    "RATE_CAP_BREACH": {
        "basis_code": "BASIS-RATE",
        "policy_ref": "DMG-RULE-15",
        "recommended_action": "DISPUTE_RATE_CAP",
        "weight": 0.15,
    },
    "WAIVER_NOT_NETTED": {
        "basis_code": "BASIS-CREDIT",
        "policy_ref": "DMG-RULE-18",
        "recommended_action": "CLAIM_CREDIT_NOT_NETTED",
        "weight": 0.13,
    },
    "DUPLICATE_CHARGE": {
        "basis_code": "BASIS-DUPLICATE",
        "policy_ref": "DMG-RULE-11",
        "recommended_action": "CLAIM_DUPLICATE_REFUND",
        "weight": 0.20,
    },
}

MIN_CASE_USD = 400.0
CLEAN_PROB = 0.80


def d(s: str) -> date:
    return date.fromisoformat(s)


def iso(dt: date) -> str:
    return dt.isoformat()


def pick_weighted(rng: random.Random, items: list[tuple[str, float]]) -> str:
    total = sum(w for _, w in items)
    r = rng.random() * total
    upto = 0.0
    for name, w in items:
        upto += w
        if r <= upto:
            return name
    return items[-1][0]


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Minimal YAML-frontmatter reader for `key: value` lines only."""
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        return {}, text
    meta: dict[str, str] = {}
    for raw in lines[1:end]:
        if ":" in raw:
            k, v = raw.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    body = "\n".join(lines[end + 1:]).strip()
    return meta, body


def chunk_markdown(body: str) -> list[tuple[str, str]]:
    """Splits a markdown doc into (section_title, text) chunks by `## ` headings."""
    chunks: list[tuple[str, str]] = []
    current_title = "Overview"
    buf: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            text = "\n".join(buf).strip()
            if text:
                chunks.append((current_title, text))
            current_title = line[3:].strip()
            buf = []
        elif line.startswith("# "):
            # document title from H1 becomes part of the overview if body exists
            continue
        else:
            buf.append(line)
    text = "\n".join(buf).strip()
    if text:
        chunks.append((current_title, text))
    return chunks


# ---------------------------------------------------------------------------
# Warehouse generation
# ---------------------------------------------------------------------------

def pick_container_type(rng: random.Random) -> str:
    return pick_weighted(rng, CONTAINER_TYPES)


def generate_warehouse(as_of: date, rng: random.Random):
    carriers_rows = []
    contracts_rows = []
    for c in CARRIERS:
        carriers_rows.append({**c})
        t = CONTRACTS[c["carrier_id"]]
        contracts_rows.append(
            {
                "contract_ref": t["contract_ref"],
                "carrier_id": c["carrier_id"],
                "effective_from": "2026-01-01",
                "free_days_demurrage": t["free_days_demurrage"],
                "free_days_detention": t["free_days_detention"],
                "demurrage_rate_usd": t["demurrage_rate_usd"],
                "detention_rate_usd": t["detention_rate_usd"],
                "rate_cap_demurrage_usd": t["rate_cap_demurrage_usd"],
                "rate_cap_detention_usd": t["rate_cap_detention_usd"],
                "dispute_window_days": t["dispute_window_days"],
                "holiday_excluded": t["holiday_excluded"],
            }
        )

    containers_rows = []
    invoices_rows = []
    issue_meta = {}

    n_shipments = 1400
    invoice_seq = 0
    container_seq = 0
    bol_seq = 0

    error_items = [(k, v["weight"]) for k, v in ISSUE_TYPES.items()]

    for _ in range(n_shipments):
        container_seq += 1
        bol_seq += 1
        carrier = rng.choice(CARRIERS)
        carrier_id = carrier["carrier_id"]
        cname = carrier["carrier_name"]
        t = CONTRACTS[carrier_id]
        port_code = rng.choice(CARRIER_PORTS[carrier_id])
        port = PORTS[port_code]
        bu = rng.choice(list(BUSINESS_UNITS.keys()))
        commodity = rng.choice(BUSINESS_UNITS[bu])
        ctype = pick_container_type(rng)

        # Timeline built backward from a guaranteed-past invoice date:
        # invoice_date is 4-150 days before snapshot; all event dates precede it.
        invoice_date = as_of - timedelta(days=rng.randint(4, 150))
        det_lag = pick_weighted(rng, [("short", 0.72), ("long", 0.28)])
        if det_lag == "short":
            det_days = rng.randint(2, 14)
        else:
            det_days = rng.randint(15, 28)
        gate_lag = pick_weighted(
            rng,
            [
                ("short", 0.55),   # 0-5 days
                ("medium", 0.22),  # 6-10 days
                ("long", 0.15),    # 11-18 days
                ("extreme", 0.08), # 19-28 days
            ],
        )
        if gate_lag == "short":
            dem_days = rng.randint(0, 5)
        elif gate_lag == "medium":
            dem_days = rng.randint(6, 10)
        elif gate_lag == "long":
            dem_days = rng.randint(11, 18)
        else:
            dem_days = rng.randint(19, 28)

        empty_return = invoice_date - timedelta(days=rng.randint(2, 9))
        gate_out = empty_return - timedelta(days=det_days)
        available = gate_out - timedelta(days=dem_days)
        discharge = available - timedelta(days=rng.randint(0, 6))
        due_date = invoice_date + timedelta(days=30)
        deadline = invoice_date + timedelta(days=t["dispute_window_days"])

        port_closed_days = rng.randint(1, 3) if rng.random() < 0.55 else 0
        holiday_weekend_days = rng.randint(1, 4) if rng.random() < 0.75 else 0
        customs_hold_days = rng.randint(1, 2) if rng.random() < 0.25 else 0

        dem_window = (gate_out - available).days
        det_window = (empty_return - gate_out).days
        holiday_reduction = holiday_weekend_days if t["holiday_excluded"] else 0
        comp_dem = max(0, dem_window - t["free_days_demurrage"] - port_closed_days - holiday_reduction)
        comp_det = max(0, det_window - t["free_days_detention"])
        rd = t["demurrage_rate_usd"]
        rt = t["detention_rate_usd"]

        container_id = f"CNTR-2026-{container_seq:04d}"
        bol_reference = f"BOL-{port_code}-{bol_seq:05d}"
        container = {
            "container_id": container_id,
            "carrier_id": carrier_id,
            "port_code": port_code,
            "port_name": port["port_name"],
            "region": port["region"],
            "business_unit": bu,
            "commodity": commodity,
            "container_type": ctype,
            "discharge_date": iso(discharge),
            "available_date": iso(available),
            "gate_out_date": iso(gate_out),
            "empty_return_date": iso(empty_return),
            "port_closed_days": port_closed_days,
            "holiday_weekend_days": holiday_weekend_days,
            "customs_hold_days": customs_hold_days,
            "bol_reference": bol_reference,
        }
        containers_rows.append(container)

        # Choose issue type; fall back to an always-applicable error if not applicable
        issue = "CLEAN" if rng.random() < CLEAN_PROB else pick_weighted(rng, error_items)
        if issue == "HOLIDAY_WEEKEND_COUNTED" and not (t["holiday_excluded"] and holiday_weekend_days > 0):
            issue = "FREE_TIME_NOT_APPLIED"
        if issue == "PORT_CLOSURE_WAIVER" and port_closed_days <= 0:
            issue = "FREE_TIME_NOT_APPLIED"
        if issue == "DETENTION_STARTS_EARLY" and (gate_out - available).days <= 0:
            issue = "FREE_TIME_NOT_APPLIED"
        if issue == "RATE_CAP_BREACH" and (comp_dem + comp_det) <= 0:
            issue = "FREE_TIME_NOT_APPLIED"
        if issue == "DUPLICATE_CHARGE" and (comp_dem * rd + comp_det * rt) <= 0:
            issue = "FREE_TIME_NOT_APPLIED"

        compliant = comp_dem * rd + comp_det * rt
        billed_dem_days = comp_dem
        billed_det_days = comp_det
        extra = 0.0
        billed_amount = compliant

        if issue == "CLEAN":
            pass
        elif issue == "FREE_TIME_NOT_APPLIED":
            # Carrier forgot to deduct free days on one charge type
            use_dem = (rng.random() < 0.5 and dem_window > 0) or det_window <= 0
            if use_dem:
                extra_days = min(t["free_days_demurrage"], dem_window)
                extra = extra_days * rd
                billed_dem_days = comp_dem + extra_days
            else:
                extra_days = min(t["free_days_detention"], det_window)
                extra = extra_days * rt
                billed_det_days = comp_det + extra_days
        elif issue == "HOLIDAY_WEEKEND_COUNTED":
            extra = holiday_weekend_days * rd
            billed_dem_days = comp_dem + holiday_weekend_days
        elif issue == "PORT_CLOSURE_WAIVER":
            extra = port_closed_days * rd
            billed_dem_days = comp_dem + port_closed_days
        elif issue == "DETENTION_STARTS_EARLY":
            pre_gate = (gate_out - available).days
            extra = pre_gate * rt
            billed_det_days = comp_det + pre_gate
        elif issue == "RATE_CAP_BREACH":
            uplift = rng.uniform(0.18, 0.42)
            extra = round(compliant * uplift, 2)
        elif issue == "WAIVER_NOT_NETTED":
            waiver_days = rng.randint(1, 3)
            extra = waiver_days * rd
            billed_dem_days = comp_dem + waiver_days

        if issue == "DUPLICATE_CHARGE":
            # First invoice is clean; second is an exact duplicate billed in full
            invoice_seq += 1
            inv1 = {
                "invoice_id": f"INV-2026-{invoice_seq:04d}",
                "container_id": container_id,
                "carrier_id": carrier_id,
                "carrier_name": cname,
                "invoice_date": iso(invoice_date),
                "due_date": iso(due_date),
                "billed_demurrage_days": comp_dem,
                "billed_detention_days": comp_det,
                "billed_amount_usd": round(compliant, 2),
                "compliant_amount_usd": round(compliant, 2),
                "overcharge_usd": 0.0,
                "issue_type": "CLEAN",
                "basis_code": None,
                "policy_ref": None,
                "paid_status": rng.choice(["PAID", "PAID", "OPEN"]),
                "dispute_deadline": iso(deadline),
            }
            invoices_rows.append(inv1)
            invoice_seq += 1
            inv2 = {
                **inv1,
                "invoice_id": f"INV-2026-{invoice_seq:04d}",
                "compliant_amount_usd": 0.0,
                "overcharge_usd": round(compliant, 2),
                "issue_type": "DUPLICATE_CHARGE",
                "basis_code": "BASIS-DUPLICATE",
                "policy_ref": "DMG-RULE-11",
                "paid_status": "OPEN",
            }
            invoices_rows.append(inv2)
            issue_meta[inv2["invoice_id"]] = {
                "container": container,
                "contract": t,
                "issue_type": "DUPLICATE_CHARGE",
                "billed_dem_days": comp_dem,
                "billed_det_days": comp_det,
                "comp_dem": comp_dem,
                "comp_det": comp_det,
            }
            continue

        billed_amount = round(compliant + extra, 2) if issue != "RATE_CAP_BREACH" else round(compliant + extra, 2)
        overcharge = round(billed_amount - compliant, 2)
        # Guard against floating point dust
        if overcharge < 0.01:
            issue = "CLEAN"
            overcharge = 0.0
            billed_amount = round(compliant, 2)

        invoice_seq += 1
        inv = {
            "invoice_id": f"INV-2026-{invoice_seq:04d}",
            "container_id": container_id,
            "carrier_id": carrier_id,
            "carrier_name": cname,
            "invoice_date": iso(invoice_date),
            "due_date": iso(due_date),
            "billed_demurrage_days": int(billed_dem_days),
            "billed_detention_days": int(billed_det_days),
            "billed_amount_usd": round(billed_amount, 2),
            "compliant_amount_usd": round(compliant, 2),
            "overcharge_usd": round(overcharge, 2),
            "issue_type": issue,
            "basis_code": ISSUE_TYPES[issue]["basis_code"] if issue != "CLEAN" else None,
            "policy_ref": ISSUE_TYPES[issue]["policy_ref"] if issue != "CLEAN" else None,
            "paid_status": rng.choice(["PAID", "PAID", "OPEN"]),
            "dispute_deadline": iso(deadline),
        }
        invoices_rows.append(inv)
        if issue != "CLEAN":
            issue_meta[inv["invoice_id"]] = {
                "container": container,
                "contract": t,
                "issue_type": issue,
                "billed_dem_days": int(billed_dem_days),
                "billed_det_days": int(billed_det_days),
                "comp_dem": comp_dem,
                "comp_det": comp_det,
            }

    return carriers_rows, contracts_rows, containers_rows, invoices_rows, issue_meta


# ---------------------------------------------------------------------------
# Policy DB
# ---------------------------------------------------------------------------

def build_policy_db(db_path: Path, policy_dir: Path) -> list[dict]:
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE policy_docs (
          policy_ref TEXT PRIMARY KEY,
          title TEXT NOT NULL,
          doc_type TEXT NOT NULL,
          verified TEXT NOT NULL,
          full_text TEXT NOT NULL
        );
        CREATE TABLE policy_chunks (
          chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
          policy_ref TEXT NOT NULL,
          title TEXT NOT NULL,
          section TEXT NOT NULL,
          chunk_order INTEGER NOT NULL,
          text TEXT NOT NULL
        );
        """
    )
    docs = []
    for md in sorted(policy_dir.glob("*.md")):
        meta, body = parse_frontmatter(md.read_text(encoding="utf-8"))
        ref = meta.get("policy_ref")
        title = meta.get("title")
        if not ref or not title:
            continue
        docs.append({"policy_ref": ref, "title": title, "doc_type": meta.get("doc_type", "policy"), "verified": meta.get("verified", ""), "full_text": body})
    docs.sort(key=lambda x: x["policy_ref"])
    for doc in docs:
        conn.execute(
            "INSERT INTO policy_docs(policy_ref,title,doc_type,verified,full_text) VALUES (?,?,?,?,?)",
            (doc["policy_ref"], doc["title"], doc["doc_type"], doc["verified"], doc["full_text"]),
        )
        for order, (section, text) in enumerate(chunk_markdown(doc["full_text"]), start=1):
            conn.execute(
                "INSERT INTO policy_chunks(policy_ref,title,section,chunk_order,text) VALUES (?,?,?,?,?)",
                (doc["policy_ref"], doc["title"], section, order, text),
            )
    # Full-text search index over chunks (porter stemming + unicode)
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE policy_search_idx USING fts5("
            "policy_ref UNINDEXED, title, section, text, tokenize='porter unicode61')"
        )
        conn.execute(
            "INSERT INTO policy_search_idx(policy_ref,title,section,text) "
            "SELECT policy_ref,title,section,text FROM policy_chunks"
        )
        conn.commit()
    except sqlite3.OperationalError as exc:  # pragma: no cover - depends on sqlite build
        conn.rollback()
        raise SystemExit(f"SQLite FTS5 is required to build the policy index: {exc}")
    conn.close()
    return docs


# ---------------------------------------------------------------------------
# Operational (recovery) DB
# ---------------------------------------------------------------------------

def build_ops_db(db_path: Path, as_of: date, invoices_rows: list[dict], issue_meta: dict):
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE ops_meta (
          key TEXT PRIMARY KEY,
          value TEXT NOT NULL
        );
        CREATE TABLE recovery_cases (
          case_id TEXT PRIMARY KEY,
          invoice_id TEXT NOT NULL UNIQUE,
          container_id TEXT NOT NULL,
          carrier_id TEXT NOT NULL,
          carrier_name TEXT NOT NULL,
          region TEXT NOT NULL,
          port_code TEXT NOT NULL,
          issue_type TEXT NOT NULL,
          basis_code TEXT NOT NULL,
          policy_ref TEXT NOT NULL,
          expected_recovery_usd REAL NOT NULL,
          invoice_date TEXT NOT NULL,
          deadline_date TEXT NOT NULL,
          recommended_action TEXT NOT NULL,
          case_status TEXT NOT NULL,
          opened_date TEXT,
          filed_at TEXT,
          resolved_at TEXT,
          evidence_status TEXT NOT NULL,
          evidence_summary TEXT NOT NULL,
          evidence_pack_ref TEXT NOT NULL
        );
        CREATE TABLE recovery_actions (
          action_id INTEGER PRIMARY KEY AUTOINCREMENT,
          case_id TEXT NOT NULL,
          invoice_id TEXT NOT NULL,
          container_id TEXT NOT NULL,
          carrier_id TEXT NOT NULL,
          action_type TEXT NOT NULL,
          recovery_amount_usd REAL NOT NULL,
          basis_code TEXT NOT NULL,
          policy_ref TEXT NOT NULL,
          actor_id TEXT NOT NULL,
          notes TEXT,
          created_at TEXT NOT NULL
        );
        CREATE INDEX idx_cases_status ON recovery_cases(case_status);
        CREATE INDEX idx_actions_case ON recovery_actions(case_id);
        """
    )

    candidates = []
    for inv in invoices_rows:
        if inv["overcharge_usd"] >= MIN_CASE_USD:
            meta = issue_meta.get(inv["invoice_id"])
            if meta is None:
                continue
            candidates.append((inv, meta))

    # Enumeration assigned in deadline order so urgent cases get memorable low ids
    candidates.sort(key=lambda pair: (pair[0]["dispute_deadline"], pair[0]["invoice_id"]))

    case_counter = 0
    records = []
    for inv, meta in candidates:
        case_counter += 1
        container = meta["container"]
        contract = meta["contract"]
        issue_type = meta["issue_type"]
        im = ISSUE_TYPES[issue_type]
        case_id = f"RCO-2026-{case_counter:04d}"
        deadline = d(inv["dispute_deadline"])
        inv_date = d(inv["invoice_date"])
        opened = min(as_of, inv_date + timedelta(days=2))
        bol = container["bol_reference"]
        cref = contract["contract_ref"]
        evidence_by_issue = {
            "FREE_TIME_NOT_APPLIED": f"Invoice copy, signed B/L {bol}, gate-out log, tariff sheet {cref}",
            "HOLIDAY_WEEKEND_COUNTED": f"Invoice copy, B/L {bol}, terminal holiday calendar, tariff sheet {cref}",
            "PORT_CLOSURE_WAIVER": f"Invoice copy, terminal closure notice, port authority bulletin, gate-out log {bol}",
            "DETENTION_STARTS_EARLY": f"Invoice copy, B/L {bol}, gate-out receipt, empty-return receipt",
            "RATE_CAP_BREACH": f"Invoice copy, tariff rate annex {cref}, chargeable-day worksheet",
            "WAIVER_NOT_NETTED": "Carrier waiver approval / credit memo, invoice copy, day-by-day calculation",
            "DUPLICATE_CHARGE": f"Both invoice copies, remittance advice, single-cycle gate-out & return logs {bol}",
        }
        records.append(
            {
                "case_id": case_id,
                "invoice": inv,
                "meta": meta,
                "deadline": deadline,
                "invoice_date": inv_date,
                "opened": opened,
                "expected_recovery_usd": round(inv["overcharge_usd"], 2),
                "basis_code": im["basis_code"],
                "policy_ref": im["policy_ref"],
                "recommended_action": im["recommended_action"],
                "evidence_summary": evidence_by_issue[issue_type],
                "evidence_pack_ref": f"EVID-2026-{case_counter:04d}",
            }
        )

    # Partition by deadline relative to snapshot date
    future = [r for r in records if r["deadline"] > as_of]
    past = [r for r in records if r["deadline"] <= as_of]

    # --- Status assignment (deterministic) ---
    # Sort future by days-to-deadline ascending
    future.sort(key=lambda r: (r["deadline"], r["case_id"]))
    critical = [r for r in future if (r["deadline"] - as_of).days <= 7]
    non_critical = [r for r in future if (r["deadline"] - as_of).days > 7]

    def select_diverse(candidates: list[dict], quota: int, per_issue_cap: int) -> list[dict]:
        """Top-value picks with a per-issue-type cap, then fill by value."""
        selected: list[dict] = []
        selected_ids: set[str] = set()
        counts: dict[str, int] = {}
        ranked = sorted(candidates, key=lambda r: (-r["expected_recovery_usd"], r["case_id"]))
        for r in ranked:
            if len(selected) >= quota:
                break
            it = r["invoice"]["issue_type"]
            if counts.get(it, 0) < per_issue_cap:
                selected.append(r)
                selected_ids.add(r["case_id"])
                counts[it] = counts.get(it, 0) + 1
        for r in ranked:
            if len(selected) >= quota:
                break
            if r["case_id"] not in selected_ids:
                selected.append(r)
                selected_ids.add(r["case_id"])
        return selected

    at_risk_ids: set[str] = set()
    # Critical cases (deadline within 7 days): the desk works up to six
    # highest-value opportunities immediately, capped at two per root cause.
    for r in select_diverse(critical, 6, 2):
        r["status"] = "AT_RISK"
        at_risk_ids.add(r["case_id"])
    for idx, r in enumerate(critical):
        if r.get("status") != "AT_RISK":
            r["status"] = "FILED" if idx % 2 == 0 else "RECOVERED"

    # Non-critical near-term cases (next 30 days): pick the 12 best recovery
    # opportunities for the live AT_RISK queue, capped at three per root cause.
    near_term = [r for r in non_critical if (r["deadline"] - as_of).days <= 30]
    far_term = [r for r in non_critical if (r["deadline"] - as_of).days > 30]
    chosen = select_diverse(near_term, 12, 3)
    if len(chosen) < 12:
        chosen += select_diverse(far_term, 12 - len(chosen), 3)
    for r in chosen:
        r["status"] = "AT_RISK"
        at_risk_ids.add(r["case_id"])

    toggle = 0
    for r in non_critical:
        if r.get("status") != "AT_RISK":
            r["status"] = "FILED" if toggle % 2 == 0 else "RECOVERED"
            toggle += 1

    for idx, r in enumerate(past):
        r["status"] = "RECOVERED" if idx % 3 == 0 else "EXPIRED"

    action_rows = []
    for r in records:
        inv = r["invoice"]
        status = r["status"]
        if status in ("FILED", "RECOVERED"):
            # File 1-4 days after opened, but never after deadline or snapshot
            latest_file = min(as_of - timedelta(days=1), r["deadline"] - timedelta(days=3))
            filed_date = r["opened"] + timedelta(days=random_days_from_id(r["case_id"], 1, 4))
            if filed_date > latest_file:
                filed_date = max(r["opened"], latest_file)
            actor = "recovery-desk-analyst" if int(r["case_id"].split("-")[-1]) % 3 else "adk-gemini-copilot"
            action_rows.append(
                {
                    "case_id": r["case_id"],
                    "invoice_id": inv["invoice_id"],
                    "container_id": inv["container_id"],
                    "carrier_id": inv["carrier_id"],
                    "action_type": "FILE_DISPUTE",
                    "recovery_amount_usd": round(inv["overcharge_usd"], 2),
                    "basis_code": r["basis_code"],
                    "policy_ref": r["policy_ref"],
                    "actor_id": actor,
                    "notes": "Historical filed dispute (seeded audit trail)",
                    "created_at": f"{iso(filed_date)}T10:00:00Z",
                }
            )

    action_rows.sort(key=lambda a: a["created_at"])
    action_by_case = {a["case_id"]: a for a in action_rows}

    for r in records:
        inv = r["invoice"]
        container = r["meta"]["container"]
        act = action_by_case.get(r["case_id"])
        filed_at = act["created_at"] if act else None
        resolved_at = None
        if r["status"] == "RECOVERED" and act:
            resolved_at = iso(min(as_of - timedelta(days=1), d(act["created_at"][:10]) + timedelta(days=12)))
        conn.execute(
            """
            INSERT INTO recovery_cases (
              case_id, invoice_id, container_id, carrier_id, carrier_name, region, port_code,
              issue_type, basis_code, policy_ref, expected_recovery_usd, invoice_date,
              deadline_date, recommended_action, case_status, opened_date, filed_at,
              resolved_at, evidence_status, evidence_summary, evidence_pack_ref
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                r["case_id"],
                inv["invoice_id"],
                inv["container_id"],
                inv["carrier_id"],
                inv["carrier_name"],
                container["region"],
                container["port_code"],
                inv["issue_type"],
                r["basis_code"],
                r["policy_ref"],
                round(inv["overcharge_usd"], 2),
                inv["invoice_date"],
                inv["dispute_deadline"],
                r["recommended_action"],
                r["status"],
                iso(r["invoice_date"] + timedelta(days=2)) if r["status"] != "EXPIRED" else iso(r["invoice_date"]),
                filed_at,
                resolved_at,
                "READY",
                r["evidence_summary"],
                r["evidence_pack_ref"],
            ),
        )

    conn.executemany(
        """
        INSERT INTO recovery_actions (
          case_id, invoice_id, container_id, carrier_id, action_type,
          recovery_amount_usd, basis_code, policy_ref, actor_id, notes, created_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        [
            (
                a["case_id"], a["invoice_id"], a["container_id"], a["carrier_id"], a["action_type"],
                a["recovery_amount_usd"], a["basis_code"], a["policy_ref"], a["actor_id"], a["notes"], a["created_at"],
            )
            for a in action_rows
        ],
    )

    conn.executemany(
        "INSERT INTO ops_meta(key,value) VALUES (?,?)",
        [
            ("as_of_date", iso(as_of)),
            ("company", "DwellGuard Demo Importer"),
            ("currency", "USD"),
            ("min_case_usd", str(MIN_CASE_USD)),
        ],
    )

    # Guarded gated action: only an AT_RISK case with READY evidence may be filed,
    # and the trigger flips the case atomically in the same SQLite transaction.
    conn.executescript(
        """
        CREATE TRIGGER trg_recovery_actions_guard
        BEFORE INSERT ON recovery_actions
        FOR EACH ROW
        WHEN NOT EXISTS (
          SELECT 1 FROM recovery_cases
           WHERE case_id = NEW.case_id
             AND case_status = 'AT_RISK'
             AND evidence_status = 'READY'
        )
        BEGIN
          SELECT RAISE(ABORT, 'Gated action rejected: case is not an open AT_RISK case with READY evidence');
        END;

        CREATE TRIGGER trg_recovery_actions_apply
        AFTER INSERT ON recovery_actions
        FOR EACH ROW
        BEGIN
          UPDATE recovery_cases
             SET case_status = 'FILED',
                 filed_at = NEW.created_at
           WHERE case_id = NEW.case_id;
        END;
        """
    )
    conn.commit()
    conn.close()


def random_days_from_id(case_id: str, lo: int, hi: int) -> int:
    """Deterministic small pseudo-random number from the numeric part of a case id."""
    try:
        n = int(case_id.split("-")[-1])
    except ValueError:
        n = 0
    return lo + (n * 7 + 3) % (hi - lo + 1)


# ---------------------------------------------------------------------------
# SQLite writers + CSV exports
# ---------------------------------------------------------------------------

def write_warehouse_db(db_path: Path, carriers, contracts, containers, invoices):
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE carriers (
          carrier_id TEXT PRIMARY KEY,
          carrier_name TEXT NOT NULL,
          scac TEXT NOT NULL,
          headquarters TEXT NOT NULL
        );
        CREATE TABLE carrier_contracts (
          contract_ref TEXT PRIMARY KEY,
          carrier_id TEXT NOT NULL,
          effective_from TEXT NOT NULL,
          free_days_demurrage INTEGER NOT NULL,
          free_days_detention INTEGER NOT NULL,
          demurrage_rate_usd REAL NOT NULL,
          detention_rate_usd REAL NOT NULL,
          rate_cap_demurrage_usd REAL NOT NULL,
          rate_cap_detention_usd REAL NOT NULL,
          dispute_window_days INTEGER NOT NULL,
          holiday_excluded INTEGER NOT NULL
        );
        CREATE TABLE containers (
          container_id TEXT PRIMARY KEY,
          carrier_id TEXT NOT NULL,
          port_code TEXT NOT NULL,
          port_name TEXT NOT NULL,
          region TEXT NOT NULL,
          business_unit TEXT NOT NULL,
          commodity TEXT NOT NULL,
          container_type TEXT NOT NULL,
          discharge_date TEXT NOT NULL,
          available_date TEXT NOT NULL,
          gate_out_date TEXT NOT NULL,
          empty_return_date TEXT NOT NULL,
          port_closed_days INTEGER NOT NULL,
          holiday_weekend_days INTEGER NOT NULL,
          customs_hold_days INTEGER NOT NULL,
          bol_reference TEXT NOT NULL
        );
        CREATE TABLE invoices (
          invoice_id TEXT PRIMARY KEY,
          container_id TEXT NOT NULL,
          carrier_id TEXT NOT NULL,
          carrier_name TEXT NOT NULL,
          invoice_date TEXT NOT NULL,
          due_date TEXT NOT NULL,
          billed_demurrage_days INTEGER NOT NULL,
          billed_detention_days INTEGER NOT NULL,
          billed_amount_usd REAL NOT NULL,
          compliant_amount_usd REAL NOT NULL,
          overcharge_usd REAL NOT NULL,
          issue_type TEXT NOT NULL,
          basis_code TEXT,
          policy_ref TEXT,
          paid_status TEXT NOT NULL,
          dispute_deadline TEXT NOT NULL
        );
        CREATE INDEX idx_invoices_container ON invoices(container_id);
        CREATE INDEX idx_invoices_carrier ON invoices(carrier_id);
        """
    )

    def insert_many(table: str, rows: list[dict]):
        if not rows:
            return
        cols = list(rows[0].keys())
        sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join(['?'] * len(cols))})"
        conn.executemany(sql, [[r[c] for c in cols] for r in rows])

    insert_many("carriers", carriers)
    insert_many("carrier_contracts", contracts)
    insert_many("containers", containers)
    insert_many("invoices", invoices)
    conn.commit()
    conn.close()


def export_csvs(out_dir: Path, carriers, contracts, containers, invoices, case_rows, action_rows):
    csv_dir = out_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)

    def dump(name: str, rows: list[dict]):
        if not rows:
            return
        cols = list(rows[0].keys())
        with (csv_dir / f"{name}.csv").open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=cols)
            writer.writeheader()
            writer.writerows(rows)

    dump("carriers", carriers)
    dump("carrier_contracts", contracts)
    dump("containers", containers)
    dump("invoices", invoices)
    dump("recovery_cases", case_rows)
    dump("recovery_actions", action_rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build(as_of: date, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    carriers, contracts, containers, invoices, issue_meta = generate_warehouse(as_of, rng)

    wh_path = out_dir / "dwellguard_wh.db"
    ops_path = out_dir / "dwellguard_ops.db"
    policy_path = out_dir / "dwellguard_policy.db"

    write_warehouse_db(wh_path, carriers, contracts, containers, invoices)
    build_ops_db(ops_path, as_of, invoices, issue_meta)
    docs = build_policy_db(policy_path, ROOT / "policy")

    # Export tables as CSV for portability / notebook use
    ops_conn = sqlite3.connect(ops_path)
    ops_conn.row_factory = sqlite3.Row
    case_rows = [dict(r) for r in ops_conn.execute("SELECT * FROM recovery_cases ORDER BY case_id")]
    action_rows = [dict(r) for r in ops_conn.execute("SELECT * FROM recovery_actions ORDER BY action_id")]
    ops_conn.close()
    export_csvs(out_dir, carriers, contracts, containers, invoices, case_rows, action_rows)

    # ---- facts for eval + reporting ----
    wh = sqlite3.connect(wh_path)
    wh.row_factory = sqlite3.Row
    totals = wh.execute(
        "SELECT COUNT(*) AS n, ROUND(SUM(billed_amount_usd),2) AS billed, "
        "ROUND(SUM(overcharge_usd),2) AS leakage, "
        "ROUND(100.0*SUM(overcharge_usd)/SUM(billed_amount_usd),2) AS leakage_rate_pct "
        "FROM invoices"
    ).fetchone()
    top_region = wh.execute(
        "SELECT c.region, ROUND(SUM(i.overcharge_usd),2) AS leakage FROM invoices i "
        "JOIN containers c USING(container_id) GROUP BY c.region ORDER BY leakage DESC LIMIT 1"
    ).fetchone()
    top_carrier = wh.execute(
        "SELECT carrier_name, ROUND(SUM(overcharge_usd),2) AS leakage FROM invoices "
        "GROUP BY carrier_name ORDER BY leakage DESC LIMIT 1"
    ).fetchone()
    top_issue = wh.execute(
        "SELECT issue_type, ROUND(SUM(overcharge_usd),2) AS leakage, COUNT(*) AS invoices FROM invoices "
        "WHERE issue_type <> 'CLEAN' GROUP BY issue_type ORDER BY leakage DESC LIMIT 1"
    ).fetchone()
    issue_breakdown = [dict(r) for r in wh.execute(
        "SELECT issue_type, COUNT(*) AS invoices, ROUND(SUM(overcharge_usd),2) AS leakage FROM invoices "
        "WHERE issue_type <> 'CLEAN' GROUP BY issue_type ORDER BY leakage DESC"
    )]
    carrier_breakdown = [dict(r) for r in wh.execute(
        "SELECT carrier_name, COUNT(*) AS invoices, ROUND(SUM(billed_amount_usd),2) AS billed, "
        "ROUND(SUM(overcharge_usd),2) AS leakage FROM invoices GROUP BY carrier_name ORDER BY leakage DESC"
    )]
    region_breakdown = [dict(r) for r in wh.execute(
        "SELECT c.region, COUNT(*) AS invoices, ROUND(SUM(i.billed_amount_usd),2) AS billed, "
        "ROUND(SUM(i.overcharge_usd),2) AS leakage FROM invoices i JOIN containers c USING(container_id) "
        "GROUP BY c.region ORDER BY leakage DESC"
    )]
    wh.close()

    ops = sqlite3.connect(ops_path)
    ops.row_factory = sqlite3.Row
    kpis = dict(ops.execute(
        """
        WITH meta AS (SELECT value AS as_of FROM ops_meta WHERE key='as_of_date'),
        open_cases AS (SELECT * FROM recovery_cases WHERE case_status='AT_RISK')
        SELECT
          (SELECT COUNT(*) FROM open_cases) AS open_cases,
          (SELECT ROUND(COALESCE(SUM(expected_recovery_usd),0),2) FROM open_cases) AS recoverable_now_usd,
          (SELECT COUNT(*) FROM open_cases, meta WHERE julianday(deadline_date) - julianday(as_of) <= 7) AS critical_cases,
          (SELECT ROUND(COALESCE(SUM(expected_recovery_usd),0),2) FROM open_cases, meta WHERE julianday(deadline_date) - julianday(as_of) <= 7) AS critical_usd,
          (SELECT COUNT(*) FROM recovery_actions) AS filed_disputes,
          (SELECT ROUND(COALESCE(SUM(recovery_amount_usd),0),2) FROM recovery_actions) AS recovery_secured_usd,
          (SELECT COUNT(*) FROM recovery_cases WHERE case_status='RECOVERED') AS recovered_cases,
          (SELECT COUNT(*) FROM recovery_cases WHERE case_status='EXPIRED') AS expired_cases
        """
    ).fetchone())
    first_critical = ops.execute(
        "SELECT case_id, carrier_name, region, issue_type, expected_recovery_usd, deadline_date, "
        "CAST(julianday(deadline_date) - julianday((SELECT value FROM ops_meta WHERE key='as_of_date')) AS INTEGER) AS days_left "
        "FROM recovery_cases WHERE case_status='AT_RISK' ORDER BY deadline_date, case_id LIMIT 1"
    ).fetchone()
    open_by_region = [dict(r) for r in ops.execute(
        "SELECT region, COUNT(*) AS cases, ROUND(SUM(expected_recovery_usd),2) AS recoverable_usd "
        "FROM recovery_cases WHERE case_status='AT_RISK' GROUP BY region ORDER BY recoverable_usd DESC"
    )]
    status_counts = {r["case_status"]: r["n"] for r in ops.execute(
        "SELECT case_status, COUNT(*) AS n FROM recovery_cases GROUP BY case_status"
    )}
    ops.close()

    facts = {
        "as_of_date": iso(as_of),
        "invoices_audited": totals["n"],
        "total_billed_usd": totals["billed"],
        "identified_leakage_usd": totals["leakage"],
        "leakage_rate_pct": totals["leakage_rate_pct"],
        "top_region_by_leakage": top_region["region"],
        "top_region_leakage_usd": top_region["leakage"],
        "top_carrier_by_leakage": top_carrier["carrier_name"],
        "top_carrier_leakage_usd": top_carrier["leakage"],
        "top_issue_type": top_issue["issue_type"],
        "top_issue_leakage_usd": top_issue["leakage"],
        "kpis": kpis,
        "first_open_case": dict(first_critical) if first_critical else None,
        "open_by_region": open_by_region,
        "status_counts": status_counts,
        "policy_docs": [doc["policy_ref"] for doc in docs],
        "issue_breakdown": issue_breakdown,
        "carrier_breakdown": carrier_breakdown,
        "region_breakdown": region_breakdown,
    }
    (out_dir / "eval_facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    (out_dir / "dataset_summary.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    return facts


def main():
    parser = argparse.ArgumentParser(description="Generate the DwellGuard synthetic dataset.")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Snapshot date (YYYY-MM-DD), default today.")
    parser.add_argument("--out-dir", default=str(ROOT / "data"), help="Directory for SQLite/CSV outputs.")
    args = parser.parse_args()
    facts = build(d(args.as_of), Path(args.out_dir))

    print("DwellGuard dataset built successfully")
    print(f"  as_of_date              : {facts['as_of_date']}")
    print(f"  invoices audited        : {facts['invoices_audited']:,}")
    print(f"  total billed (USD)      : ${facts['total_billed_usd']:,.2f}")
    print(f"  identified leakage (USD): ${facts['identified_leakage_usd']:,.2f} ({facts['leakage_rate_pct']}%)")
    print(f"  top region / carrier    : {facts['top_region_by_leakage']} / {facts['top_carrier_by_leakage']}")
    print(f"  top issue type          : {facts['top_issue_type']} (${facts['top_issue_leakage_usd']:,.2f})")
    k = facts["kpis"]
    print(f"  open cases              : {k['open_cases']} (${k['recoverable_now_usd']:,.2f} recoverable now)")
    print(f"  critical cases (<=7d)   : {k['critical_cases']} (${k['critical_usd']:,.2f})")
    print(f"  filed / secured         : {k['filed_disputes']} (${k['recovery_secured_usd']:,.2f})")
    print(f"  status counts           : {facts['status_counts']}")
    if facts["first_open_case"]:
        fc = facts["first_open_case"]
        print(f"  first open case         : {fc['case_id']} ({fc['days_left']} days left, ${fc['expected_recovery_usd']:,.2f})")


if __name__ == "__main__":
    main()
