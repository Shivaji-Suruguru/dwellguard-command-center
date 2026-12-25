---
type: table-context
title: dwellguard_ops.recovery_cases
description: Recovery case queue and history with expected recovery USD, policy basis, deadline, evidence pack summary, case status, and recommended action.
sources:
  - data/generate_dwellguard_data.py
  - policy/DMG-POL-2026-02_dispute_filing.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_ops.recovery_cases`

## Grain & Primary Key
- One row per `case_id` (`RCO-2026-XXXX`); `invoice_id` is unique. Each case corresponds to one warehouse invoice with `overcharge_usd >= 400`.

## Case Status Lifecycle
| `case_status` | Meaning | Notes |
|---|---|---|
| `AT_RISK` | Open — needs action before the deadline | Counted in Open At-Risk Cases and Recoverable Now |
| `FILED` | Dispute filed through the gated action | Set atomically by the `ops_file_dispute` trigger; `filed_at` populated |
| `RECOVERED` | Historical dispute that was paid / credited | Closed, `resolved_at` populated |
| `EXPIRED` | Deadline passed before a dispute was filed | Recovery right lost |

## Critical Column Semantics
- **`expected_recovery_usd`**: Expected cash recovery = invoice overcharge; only `AT_RISK` rows with `deadline_date >= as_of_date` count toward Recoverable Now.
- **`deadline_date`**: `invoice_date + dispute_window_days` from the carrier contract; `days_to_deadline = julianday(deadline_date) - julianday(as_of_date)`.
- **`evidence_status`**: All seeded rows are `READY`; a dispute requires `AT_RISK` + `READY` + unexpired deadline.
- **`basis_code` / `policy_ref`**: Governing claim basis and policy (e.g. `BASIS-FREETIME` / `DMG-RULE-04`).
- **`recommended_action`**: Internal next-step code (`FILE_DISPUTE_FREE_TIME`, `DISPUTE_DETENTION_CLOCK`, `CLAIM_DUPLICATE_REFUND`, ...) — translate to plain English.

## Verified SQL (Open At-Risk Cases)
```sql
SELECT case_id, invoice_id, carrier_name, region, issue_type,
       expected_recovery_usd, deadline_date, evidence_status
FROM recovery_cases
WHERE case_status = 'AT_RISK'
ORDER BY deadline_date ASC, expected_recovery_usd DESC;
```

## Snapshot Values (`as_of_date = 2026-12-25`)
- 18 open `AT_RISK` cases worth `$27,139.45`; 6 are deadline-critical (within 7 days) worth `$11,159.45`.
- Historical statuses: 98 `FILED` (plus new ones filed through the app), 65 `RECOVERED`, 59 `EXPIRED`.
