---
policy_ref: DMG-POL-2026-01
title: Demurrage & Detention Recovery Charter
doc_type: policy
verified: "2026-12-01"
---

# Demurrage & Detention Recovery Charter (`DMG-POL-2026-01`)

## Purpose
This charter defines how DwellGuard's Recovery Desk identifies, validates, and recovers
overcharges on ocean freight demurrage and detention (D&D) invoices. It is the root
policy for every other rule and waiver in this context set.

## Core Definitions
- **Demurrage** is charged by the ocean carrier when a loaded container stays at the
  terminal beyond the contracted free time. The chargeable clock runs from the day
  after the container is both discharged and available for pickup until the gate-out day.
- **Detention** is charged when the container is held outside the terminal (at the
  importer's yard or a distribution centre) beyond the contracted free time. The clock
  runs from gate-out until the empty container is returned to the carrier's depot.
- **Free time** is the number of calendar days granted by the carrier contract before
  any demurrage or detention charge may start. Free days are never billable.
- **Compliant amount** is the amount the carrier is contractually entitled to charge
  after applying free time, waivers, weekend/holiday exclusions, credit memos, and rate caps.

## Recovery Eligibility
An invoice line creates a recovery case when the calculated overcharge is at least
**USD 400** (`overcharge_usd = billed_amount_usd - compliant_amount_usd`). Overcharges
below USD 400 are logged as leakage but are not opened as individual recovery cases.

## KPI Definitions
- **Identified Leakage** = sum of `overcharge_usd` across all audited invoices.
- **Recoverable Now** = sum of `expected_recovery_usd` for recovery cases in status `AT_RISK`
  whose dispute deadline is on or after the snapshot date.
- **Deadline Watch** = open recovery cases whose deadline is within 7 days of the snapshot date.
- **Recovery Secured** = sum of `recovery_amount_usd` for every dispute filed through the
  gated action and recorded in the recovery ledger.
