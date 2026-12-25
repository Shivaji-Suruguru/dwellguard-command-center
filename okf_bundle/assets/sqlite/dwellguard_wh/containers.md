---
type: table-context
title: dwellguard_wh.containers
description: Container event timeline and dimensions (region, port, business unit, commodity, discharge, availability, gate-out, empty return, closures, holidays, customs holds).
sources:
  - data/generate_dwellguard_data.py
  - policy/DMG-RULE-05_detention_clock.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_wh.containers`

## Grain & Primary Key
- One row per `container_id` (`CNTR-2026-XXXX`), joined to `invoices` on `container_id`.

## Critical Column Semantics
- **Demurrage window:** `gate_out_date - available_date` in days. Availability is the later of discharge + terminal release; free demurrage days are then deducted.
- **Detention window:** `empty_return_date - gate_out_date` in days, less free detention days.
- **`port_closed_days`**: Days the terminal or port was closed (port disruption / force majeure waiver candidate).
- **`holiday_weekend_days`**: Weekend or terminal-holiday days inside the demurrage window; only excludable when the carrier contract has `holiday_excluded = 1`.
- **`customs_hold_days`**: Customs hold days outside the importer's control (context for waivers).
- **`region`**: `North America`, `Europe`, or `APAC` (grouping key for regional analytics).

## Verified SQL (Leakage by Region)
```sql
SELECT
  c.region,
  COUNT(*) AS invoices_audited,
  ROUND(SUM(i.billed_amount_usd), 2) AS billed_usd,
  ROUND(SUM(i.overcharge_usd), 2) AS leaked_usd,
  ROUND(100.0 * SUM(CASE WHEN i.overcharge_usd > 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS invoice_error_rate_pct
FROM invoices i
JOIN containers c ON c.container_id = i.container_id
GROUP BY c.region
ORDER BY leaked_usd DESC;
```
