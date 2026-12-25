---
type: table-context
title: dwellguard_wh.carrier_contracts
description: Ocean carrier contract terms effective 2026-01-01: free demurrage/detention days, per-diem rates, rate caps, dispute window days, and weekend/holiday exclusion flag.
sources:
  - data/generate_dwellguard_data.py
  - policy/DMG-RULE-15_rate_caps.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_wh.carrier_contracts`

## Grain & Primary Key
- One row per `carrier_id` (joined to `carriers` via `carrier_id`); `contract_ref` is the business key (e.g. `DMG-CTR-2026-PCL`).

## Critical Column Semantics
- **`free_days_demurrage` / `free_days_detention`**: Contractual free days before any charge starts.
- **`demurrage_rate_usd` / `detention_rate_usd`**: Contract per-diem rate.
- **`rate_cap_demurrage_usd` / `rate_cap_detention_usd`**: Maximum billable per-diem rate (`RATE_CAP_BREACH` when exceeded).
- **`dispute_window_days`**: Days from `invoice_date` to `dispute_deadline`.
- **`holiday_excluded`**: `1` = weekends and terminal holidays are excluded from chargeable days (`DMG-RULE-07`); `0` = calendar-day billing.

## Contract Snapshot

| Carrier | Code | Free demurrage | Free detention | Demurrage rate | Detention rate | Dispute window | Holiday excluded |
|---|---|---|---|---|---|---|---|
| Oceanic Line | CAR-OCNL | 4 | 5 | $185 | $145 | 60 days | Yes |
| Pacifica Container Line | CAR-PCL | 5 | 7 | $210 | $165 | 90 days | No |
| Nordsee Lines | CAR-NORD | 3 | 4 | $195 | $150 | 45 days | No |
| Atlas Maritime | CAR-ATLS | 4 | 6 | $175 | $135 | 75 days | Yes |
