---
type: knowledge-base
title: Duplicate Invoice Recovery Rule (DMG-RULE-11)
description: When two invoices bill the same container, charge type, and period, the duplicate invoice is fully recoverable.
sources:
  - policy/DMG-RULE-11_duplicate_charges.md
verified: "2026-12-01"
---

# Policy: Duplicate Invoice Recovery Rule (`DMG-RULE-11`)

## Rule
If two invoices bill the same container for the same charge period or the same tariff component, the duplicate invoice amount is non-compliant and fully recoverable. The first invoice is audited on its own merits; the duplicate is flagged `DUPLICATE_CHARGE` with `compliant_amount_usd = 0`.

## Error Pattern
`DUPLICATE_CHARGE` (`BASIS-DUPLICATE`) — identified when `invoice_id` differs but `container_id`, charge type, and billing period match an earlier invoice. Recoverable amount = the full duplicate billed amount.

## Evidence
Both invoice copies, payment remittance advice showing both charges (if paid), and the container event timeline demonstrating a single shipment cycle.
