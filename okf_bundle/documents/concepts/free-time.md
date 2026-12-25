---
type: concept
title: Free Time
description: Contractual non-billable demurrage and detention days granted by each carrier contract, plus contract-specific holiday exclusions.
sources:
  - policy/DMG-RULE-04_free_time.md
  - policy/DMG-RULE-07_holiday_exclusions.md
  - policy/DMG-WAIVER-02_port_disruption.md
verified: "2026-12-01"
---

# Concept: Free Time

**Free time** is the number of calendar days granted by the carrier contract before demurrage or detention may start. Free days are never billable.

| Carrier | Contract | Free demurrage | Free detention | Weekend/holiday excluded | Dispute window |
|---|---|---|---|---|---|
| Oceanic Line | `DMG-CTR-2026-OCNL` | 4 | 5 | Yes (`holiday_excluded = 1`) | 60 days |
| Pacifica Container Line | `DMG-CTR-2026-PCL` | 5 | 7 | No (`holiday_excluded = 0`) | 90 days |
| Nordsee Lines | `DMG-CTR-2026-NORD` | 3 | 4 | No (`holiday_excluded = 0`) | 45 days |
| Atlas Maritime | `DMG-CTR-2026-ATLS` | 4 | 6 | Yes (`holiday_excluded = 1`) | 75 days |

**Add-on exclusions:** for contracts with `holiday_excluded = 1`, weekends and terminal holidays inside the chargeable window are not billable (`DMG-RULE-07`). Documented port closures, force majeure events, and out-of-control customs holds waive the affected days (`DMG-WAIVER-02`).

**Recoverable error:** `FREE_TIME_NOT_APPLIED` — `free_days * contract_rate` for the affected charge type, capped at the billed amount (`DMG-RULE-04`).
