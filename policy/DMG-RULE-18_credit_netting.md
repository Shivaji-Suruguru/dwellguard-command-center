---
policy_ref: DMG-RULE-18
title: Approved Waiver and Credit Memo Netting Rule
doc_type: rule
verified: "2026-12-01"
---

# Approved Waiver and Credit Memo Netting Rule (`DMG-RULE-18`)

## Rule
Approved waiver days and issued credit memos must be netted against the invoice before
payment. If the carrier already confirmed a waiver in writing or issued a credit memo
that does not appear on the invoice, the un-netted amount is recoverable.

## Billing Error Pattern
`WAIVER_NOT_NETTED` occurs when the invoice bills days that a prior written waiver or
credit memo already covered. The recoverable amount is the waived days multiplied by
the contract rate, capped at the billed amount.

## Evidence to Attach
Carrier waiver approval email or credit memo reference, invoice copy, and calculation
of the un-netted days.
