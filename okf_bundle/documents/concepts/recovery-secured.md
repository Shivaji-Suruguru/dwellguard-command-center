---
type: concept
title: Recovery Secured
description: Cumulative USD on disputes filed through the gated action and recorded in the immutable recovery ledger.
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
  - policy/DMG-POL-2026-02_dispute_filing.md
verified: "2026-12-01"
---

# Concept: Recovery Secured

**Official Formula:**
```sql
SELECT ROUND(COALESCE(SUM(recovery_amount_usd), 0), 2)
FROM recovery_actions
WHERE action_type = 'FILE_DISPUTE';
```

- Every row in `recovery_actions` represents a filed dispute and its expected recovery amount. The ledger is append-only and doubles as the audit trail (who filed what, when, under which policy).
- **Snapshot (`2026-12-25`, pristine seed)**: 98 filed disputes, `$106,107.05` Recovery Secured. Each gated filing adds exactly the case's expected recovery and increments the filed count by 1.
- **Reconciliation check after a filing:** `Open At-Risk Count - 1`, `Recoverable Now - case amount`, `Recovery Secured + case amount`.
