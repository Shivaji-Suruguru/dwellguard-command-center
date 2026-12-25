---
policy_ref: DMG-RULE-11
title: Duplicate Invoice Recovery Rule
doc_type: rule
verified: "2026-12-01"
---

# Duplicate Invoice Recovery Rule (`DMG-RULE-11`)

## Rule
If two invoices bill the same container for the same charge period or the same tariff
component, the entire duplicate invoice amount is non-compliant and recoverable. The
first invoice is audited on its own merits; the duplicate is flagged `DUPLICATE_CHARGE`
with compliant amount zero.

## Billing Error Pattern
`DUPLICATE_CHARGE` is identified when `invoice_id` differs but `container_id`, charge
type, and billing period match an earlier invoice. The recoverable amount is the full
duplicate billed amount.

## Evidence to Attach
Both invoice copies, payment remittance advice showing both charges (if paid), and the
container event timeline demonstrating a single shipment cycle.
