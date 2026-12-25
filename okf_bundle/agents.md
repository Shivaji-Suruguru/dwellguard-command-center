---
type: context-set
title: DwellGuard Demurrage & Detention Recovery Context Set
description: Authoritative business context grounding AI agents and analysts across DwellGuard's SQLite invoice-audit warehouse, live recovery operations store, and governed D&D policy documents.
status: active
verified: "2026-12-01"
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
  - policy/DMG-POL-2026-02_dispute_filing.md
  - policy/DMG-POL-2026-03_kpi_guardrails.md
  - data/generate_dwellguard_data.py
---

# DwellGuard D&D Recovery Context Set — Root Router

Use this context set when answering questions about ocean-freight **Demurrage & Detention (D&D)** invoices, carrier contract free time, leakage analytics, or recovery disputes in the DwellGuard synthetic dataset (snapshot `as_of_date = 2026-12-25`).

## Navigation
- **[Data Assets Index](./assets.md)** — Table-level guidance, cryptic code decodings, join keys, and verified SQL for the read-only warehouse (`invoices`, `containers`, `carrier_contracts`, `carriers`), the live Recovery Ops Core (`recovery_cases`, `recovery_actions`, `ops_meta`), and the Policy Context Set (`policy_docs`, `policy_chunks`).
- **[Domain Concepts & Policies Index](./documents.md)** — Official KPI formulas and governing policy documents (`DMG-POL-*`, `DMG-RULE-*`, `DMG-WAIVER-*`).

## Critical Guardrails
1. **Two different clocks:** Demurrage runs from the later of (a) the day after discharge or (b) container availability, until gate-out. Detention runs from gate-out until the empty container is returned to the carrier depot. Time before gate-out is never detention.
2. **Free days are never billable:** Apply `free_days_demurrage` and `free_days_detention` from `carrier_contracts` before counting billable days.
3. **Weekend/holiday exclusion is contract-specific:** Only contracts with `holiday_excluded = 1` (Oceanic Line, Atlas Maritime) exclude weekends and terminal holidays. Pacifica Container Line and Nordsee Lines bill calendar days.
4. **Recovery case threshold:** An invoice line with `overcharge_usd >= 400` becomes a recovery case (`RCO-2026-XXXX`); smaller overcharges remain leakage in the warehouse but are not opened as cases.
5. **One gated write action:** Only `ops_file_dispute(case_id, actor_id)` may change state. It requires an explicit case_id and is accepted only for an open `AT_RISK` case with `READY` evidence and a deadline on or after the snapshot date. Never invent a case_id.
6. **Snapshot honesty:** The demo data is deterministic and synthetic. Always report the `as_of_date` (2026-12-25) and take every dollar figure from a live tool result, never from memory.
