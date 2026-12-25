---
type: concept
title: Deadline Watch (≤ 7 days)
description: Open AT_RISK recovery cases whose dispute deadline falls within 7 calendar days of the snapshot date — worked first because expired disputes cannot be filed.
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
  - policy/DMG-POL-2026-02_dispute_filing.md
  - policy/DMG-POL-2026-03_kpi_guardrails.md
verified: "2026-12-01"
---

# Concept: Deadline Watch (≤ 7 days)

**Official Formula:**
```sql
SELECT COUNT(*) AS cases, ROUND(COALESCE(SUM(expected_recovery_usd), 0), 2) AS usd
FROM recovery_cases
WHERE case_status = 'AT_RISK'
  AND CAST(julianday(deadline_date) - julianday((SELECT value FROM ops_meta WHERE key = 'as_of_date')) AS INTEGER) BETWEEN 0 AND 7;
```

- **Humanized codes:** `days_to_deadline <= 2` → `CRITICAL`; `3–7` → still deadline watch; `<= 0` or before the snapshot date → `EXPIRED` (not counted here).
- **Why it matters:** a dispute not filed before `deadline_date` (invoice date + the carrier contract's `dispute_window_days`: Oceanic 60, Pacifica 90, Nordsee 45, Atlas 75) is written off.
- **Snapshot (`2026-12-25`):** **6 cases / $11,159.45**; the first by deadline then `case_id` is `RCO-2026-0090` (Pacifica, APAC, `FREE_TIME_NOT_APPLIED`, deadline 2026-12-26, 1 day left, `$1,155.00`, `DMG-RULE-04`).
- **Action:** file through `ops_file_dispute` only after confirming `AT_RISK` + `READY` evidence; once filed the case leaves this KPI (status becomes `FILED`).
