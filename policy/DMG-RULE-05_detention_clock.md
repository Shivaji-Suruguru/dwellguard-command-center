---
policy_ref: DMG-RULE-05
title: Detention Clock Start Rule
doc_type: rule
verified: "2026-12-01"
---

# Detention Clock Start Rule (`DMG-RULE-05`)

## Rule
Detention may only begin on the day the container is picked up from the terminal
(gate-out). Time between vessel discharge and gate-out is never detention, even when
the importer delays pickup for appointment or drayage reasons. Any invoice line that
computes detention days from discharge or vessel arrival is misapplied.

## Billing Error Pattern
`DETENTION_STARTS_EARLY` occurs when billed detention days span the discharge-to-gate-out
window. The recoverable amount is the number of pre-gate-out days multiplied by the
contract detention rate, capped at the billed amount.

## Evidence to Attach
Gate-out receipt from the terminal, empty-return receipt, and the drayage dispatch log.
