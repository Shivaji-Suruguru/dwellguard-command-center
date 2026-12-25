---
type: concept
title: Leakage Rate
description: Identified Leakage divided by Audit Scope (total billed USD), expressed as a percentage.
sources:
  - policy/DMG-POL-2026-03_kpi_guardrails.md
verified: "2026-12-01"
---

# Concept: Leakage Rate

**Official Formula:**
```sql
ROUND(100.0 * SUM(overcharge_usd) / SUM(billed_amount_usd), 2)
```

- **Identified Leakage** = `SUM(overcharge_usd)` across all audited invoices (including overcharges below the `$400` case threshold).
- **Audit Scope (Billed)** = `SUM(billed_amount_usd)` across all audited invoices.
- **Snapshot (`2026-12-25`)**: `$209,090.53 / $2,396,380.53 = 8.73%` across 1,434 invoices.

**Do not confuse** with the invoice error rate (`share of invoices with any overcharge`), which is higher because many errors are small-dollar. Always label which rate you are quoting.
