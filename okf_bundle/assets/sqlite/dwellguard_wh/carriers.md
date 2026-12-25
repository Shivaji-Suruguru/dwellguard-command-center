---
type: table-context
title: dwellguard_wh.carriers
description: Ocean carrier master data (carrier_id, carrier_name, SCAC code, headquarters).
sources:
  - data/generate_dwellguard_data.py
verified: "2026-12-01"
---

# Table Context: `dwellguard_wh.carriers`

## Grain & Primary Key
- One row per `carrier_id` (`CAR-OCNL`, `CAR-PCL`, `CAR-NORD`, `CAR-ATLS`).

## Columns
- `carrier_id` (PK), `carrier_name`, `scac`, `headquarters`.
- Join `carrier_id` to `carrier_contracts`, `invoices`, and `recovery_cases`.
- All four carriers are demo equivalents of real ocean carriers; names, SCAC codes, and contracts are synthetic.
