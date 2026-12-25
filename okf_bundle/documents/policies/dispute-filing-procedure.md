---
type: knowledge-base
title: Dispute Filing and Escalation Procedure (DMG-POL-2026-02)
description: Filing deadline, required evidence pack, and the single gated action ops_file_dispute with its actor and safety rules.
sources:
  - policy/DMG-POL-2026-02_dispute_filing.md
verified: "2026-12-01"
---

# Policy: Dispute Filing and Escalation Procedure (`DMG-POL-2026-02`)

## Filing Deadline
Every carrier contract sets `dispute_window_days`. `dispute_deadline = invoice_date + dispute_window_days`. A dispute must be filed on or before that date or the recovery right expires. Cases with 7 or fewer days remaining are `CRITICAL` and worked first.

## Evidence Pack (must all be READY)
1. Invoice copy
2. Signed bill of lading
3. Gate-out and empty-return logs
4. Carrier contract tariff sheet

## Gated Action
The single authorized write is `ops_file_dispute(case_id, actor_id)`. It atomically appends an immutable ledger row and flips the case from `AT_RISK` to `FILED`. It is accepted only for a case that is `AT_RISK` with `READY` evidence and an unexpired deadline.

**Agent rules:** invoke only on explicit user request naming a case_id; never invent a case_id; if no case is named, list open cases and ask which one to file. Default actor: `adk-gemini-copilot`.
