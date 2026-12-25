---
type: knowledge-base
title: Free Time Application Rule (DMG-RULE-04)
description: Free demurrage and detention days must be deducted before billing; violation is FREE_TIME_NOT_APPLIED.
sources:
  - policy/DMG-RULE-04_free_time.md
verified: "2026-12-01"
---

# Policy: Free Time Application Rule (`DMG-RULE-04`)

## Rule
Each carrier contract grants a fixed number of free demurrage days and free detention days. The demurrage clock starts on the later of (a) the day after vessel discharge or (b) the day the container becomes available for pickup after customs and terminal release. The first `free_days_demurrage` days are free. The first `free_days_detention` days after gate-out are free.

## Error Pattern
`FREE_TIME_NOT_APPLIED` (`BASIS-FREETIME`) — carrier bills without deducting contractual free days. Recoverable amount = `free_days * contract_rate` for the affected charge type, capped at the billed amount.

## Evidence
Signed bill of lading, terminal availability notice, gate-out record, and the carrier tariff sheet showing the free-time grant.
