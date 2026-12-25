---
type: table-context
title: dwellguard_wh.invoices
description: Audited demurrage and detention invoice lines with billed vs compliant amounts, overcharge, root-cause issue type, basis code, policy reference, and dispute deadline.
sources:
  - data/generate_dwellguard_data.py
  - policy/DMG-POL-2026-01_recovery_charter.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_wh.invoices`

## Grain & Primary Key
- One row per `invoice_id` (`INV-2026-XXXX`), referencing `containers.container_id` and `carriers.carrier_id`.
- A duplicate-charge pair produces two invoices for the same container cycle: the first is `CLEAN`, the second is `DUPLICATE_CHARGE` with `compliant_amount_usd = 0`.

## Critical Column Semantics
- **`billed_amount_usd`**: What the carrier invoiced.
- **`compliant_amount_usd`**: What the carrier is entitled to after free time, waivers, exclusions, credits, and rate caps.
- **`overcharge_usd`**: `billed_amount_usd - compliant_amount_usd`; always `>= 0`. Invoice lines at `>= 400` open a recovery case; smaller overcharges are leakage only.
- **`issue_type`**: `CLEAN` or one of `FREE_TIME_NOT_APPLIED`, `HOLIDAY_WEEKEND_COUNTED`, `PORT_CLOSURE_WAIVER`, `DETENTION_STARTS_EARLY`, `RATE_CAP_BREACH`, `WAIVER_NOT_NETTED`, `DUPLICATE_CHARGE`.
- **`policy_ref`**: Governing policy (`DMG-RULE-04`, `DMG-RULE-05`, `DMG-RULE-07`, `DMG-RULE-11`, `DMG-RULE-15`, `DMG-RULE-18`, `DMG-WAIVER-02`) or NULL when clean.

## Verified SQL (Identified Leakage and Leakage Rate)
```sql
SELECT
  COUNT(*) AS invoices_audited,
  ROUND(SUM(billed_amount_usd), 2) AS audit_scope_usd,
  ROUND(SUM(overcharge_usd), 2) AS identified_leakage_usd,
  ROUND(100.0 * SUM(overcharge_usd) / SUM(billed_amount_usd), 2) AS leakage_rate_pct
FROM invoices;
```

## Known Snapshot Values (`as_of_date = 2026-12-25`)
- 1,434 invoices audited; `$2,396,380.53` billed; `$209,090.53` identified leakage (`8.73%`).
- Snapshot-fixed values are a demo convenience; always re-run the SQL or the tool for live answers.
