---
type: table-context
title: dwellguard_ops.ops_meta
description: Key-value snapshot metadata for the Recovery Ops Core (as_of_date, company, currency, min_case_usd).
sources:
  - data/generate_dwellguard_data.py
verified: "2026-12-01"
---

# Table Context: `dwellguard_ops.ops_meta`

## Grain & Primary Key
- One row per `key`; `value` is TEXT.

## Keys
| Key | Example value | Meaning |
|---|---|---|
| `as_of_date` | `2026-12-25` | Snapshot date used for days-to-deadline math |
| `company` | `DwellGuard Demo Importer` | Demo importer name (synthetic) |
| `currency` | `USD` | All dollar figures are USD |
| `min_case_usd` | `400.0` | Minimum overcharge that opens a recovery case |

Use `(SELECT value FROM ops_meta WHERE key = 'as_of_date')` inside date arithmetic instead of hard-coding the snapshot date.
