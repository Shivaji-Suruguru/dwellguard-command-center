---
type: knowledge-base
title: Demurrage & Detention Recovery Charter (DMG-POL-2026-01)
description: Root policy defining D&D recovery eligibility, the USD 400 case threshold, and official KPI definitions.
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
verified: "2026-12-01"
---

# Policy: Demurrage & Detention Recovery Charter (`DMG-POL-2026-01`)

Root policy for every rule and waiver in the DwellGuard context set.

**Recovery eligibility:** an invoice line with `overcharge_usd = billed_amount_usd - compliant_amount_usd >= 400` opens a recovery case. Overcharges below `$400` are logged as leakage but are not opened as individual cases.

**KPI definitions:**
- Identified Leakage = `SUM(overcharge_usd)` across audited invoices.
- Recoverable Now = `SUM(expected_recovery_usd)` for open `AT_RISK` cases whose `dispute_deadline >= as_of_date`.
- Deadline Watch = open cases within 7 days of `as_of_date` (`CRITICAL`).
- Recovery Secured = `SUM(recovery_amount_usd)` for every dispute filed through the gated action and recorded in the ledger.
