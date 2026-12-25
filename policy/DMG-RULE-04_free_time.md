---
policy_ref: DMG-RULE-04
title: Free Time Application Rule
doc_type: rule
verified: "2026-12-01"
---

# Free Time Application Rule (`DMG-RULE-04`)

## Rule
Each carrier contract grants a fixed number of free demurrage days and free detention
days. The demurrage clock starts on the later of (a) the day after vessel discharge, or
(b) the day the container becomes available for pickup after customs and terminal
release. The first `free_days_demurrage` days are free. The first `free_days_detention`
days after gate-out are free.

## Billing Error Pattern
`FREE_TIME_NOT_APPLIED` occurs when the carrier bills from discharge (or from the
invoice period start) without deducting the contractual free days. The recoverable
amount is `free_days * contract_rate` for the affected charge type, capped at the
billed amount.

## Evidence to Attach
Signed bill of lading, terminal availability notice, gate-out record, and the carrier
tariff sheet showing the free-time grant.
