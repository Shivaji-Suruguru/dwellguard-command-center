---
policy_ref: DMG-RULE-07
title: Weekend and Terminal Holiday Exclusion Rule
doc_type: rule
verified: "2026-12-01"
---

# Weekend and Terminal Holiday Exclusion Rule (`DMG-RULE-07`)

## Rule
When the carrier contract sets `holiday_excluded = 1`, Saturdays, Sundays, and published
terminal holidays that fall inside the chargeable window are excluded from chargeable
days. Both demurrage and detention days must be recalculated on business days only.
Contracts with `holiday_excluded = 0` (for example Pacifica Container Line and Nordsee
Lines) bill calendar days and do not qualify for this exclusion.

## Billing Error Pattern
`HOLIDAY_WEEKEND_COUNTED` occurs when the carrier bills weekend or holiday days under a
contract that excludes them. The recoverable amount is the count of excluded days
multiplied by the contract rate for the affected charge type.

## Evidence to Attach
Terminal holiday calendar, day-by-day gate-out schedule, and the contract clause showing
the weekend/holiday exclusion.
