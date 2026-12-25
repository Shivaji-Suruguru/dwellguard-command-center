---
type: knowledge-base
title: Weekend and Terminal Holiday Exclusion Rule (DMG-RULE-07)
description: Contracts with holiday_excluded = 1 exclude Saturdays, Sundays, and published terminal holidays from chargeable days.
sources:
  - policy/DMG-RULE-07_holiday_exclusions.md
verified: "2026-12-01"
---

# Policy: Weekend and Terminal Holiday Exclusion Rule (`DMG-RULE-07`)

## Rule
When the carrier contract sets `holiday_excluded = 1` (Oceanic Line, Atlas Maritime), Saturdays, Sundays, and published terminal holidays inside the chargeable window are excluded from chargeable days. Both demurrage and detention must be recalculated on business days only. Contracts with `holiday_excluded = 0` (Pacifica Container Line, Nordsee Lines) bill calendar days and do not qualify.

## Error Pattern
`HOLIDAY_WEEKEND_COUNTED` (`BASIS-HOLIDAY`) — excluded days billed. Recoverable amount = excluded days × contract rate for the affected charge type, capped at the billed amount.

## Evidence
Terminal holiday calendar, day-by-day gate-out schedule, and the contract clause showing the exclusion.
