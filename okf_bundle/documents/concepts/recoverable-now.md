---
type: concept
title: Recoverable Now
description: Sum of expected recovery USD for open AT_RISK cases whose dispute deadline falls on or after the snapshot date.
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
  - policy/DMG-POL-2026-03_kpi_guardrails.md
verified: "2026-12-01"
---

# Concept: Recoverable Now

**Official Formula:**
```sql
SELECT ROUND(COALESCE(SUM(expected_recovery_usd), 0), 2)
FROM recovery_cases
WHERE case_status = 'AT_RISK'
  AND julianday(deadline_date) >= julianday((SELECT value FROM ops_meta WHERE key = 'as_of_date'));
```

- **Deadline Watch (≤ 7 days)** = subset of open cases with `0 <= days_to_deadline <= 7`; these are `CRITICAL` and worked first.
- **Not included:** `FILED` (already filed), `RECOVERED`, `EXPIRED`, and overcharges below `$400` that never opened a case.
- **Snapshot (`2026-12-25`)**: 18 open cases, `$27,139.45` recoverable now; 6 critical cases, `$11,159.45`.
- Filing a dispute through `ops_file_dispute` moves the case out of `AT_RISK`, so Recoverable Now decreases while Recovery Secured increases by the same amount.
