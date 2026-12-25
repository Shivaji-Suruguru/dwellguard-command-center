---
type: table-context
title: dwellguard_ops.recovery_actions
description: Immutable recovery audit ledger — one row per filed dispute, written only by the gated ops_file_dispute tool and guarded by SQLite triggers.
sources:
  - data/generate_dwellguard_data.py
  - policy/DMG-POL-2026-02_dispute_filing.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_ops.recovery_actions`

## Grain & Primary Key
- One row per `action_id` (autoincrement); references `case_id`, `invoice_id`, `container_id`, `carrier_id`.

## Critical Semantics
- **Append-only ledger.** Rows are seeded from historical `FILED` / `RECOVERED` cases and appended by `ops_file_dispute`.
- **`recovery_amount_usd`**: Expected recovery on the filed dispute; `SUM(recovery_amount_usd)` = Recovery Secured.
- **`action_type`**: Always `FILE_DISPUTE` in the current scope.
- **`actor_id`**: `recovery-desk-analyst` (seeded) or `adk-gemini-copilot` (agent-filed); recorded for audit.
- **`created_at`**: UTC ISO timestamp of filing.

## Guard Triggers (schema-first truth)
- `trg_recovery_actions_guard` (`BEFORE INSERT`): rejects inserts unless the target case is `AT_RISK` with `evidence_status = 'READY'`.
- `trg_recovery_actions_apply` (`AFTER INSERT`): flips the matching case to `FILED` and sets `filed_at = NEW.created_at` in the same transaction.

## Verified SQL (Latest Ledger Entries)
```sql
SELECT action_id, case_id, invoice_id, recovery_amount_usd, policy_ref, actor_id, created_at
FROM recovery_actions
ORDER BY action_id DESC
LIMIT 25;
```
