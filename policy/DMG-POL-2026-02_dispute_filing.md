---
policy_ref: DMG-POL-2026-02
title: Dispute Filing and Escalation Procedure
doc_type: policy
verified: "2026-12-01"
---

# Dispute Filing and Escalation Procedure (`DMG-POL-2026-02`)

## Filing Deadline
Every carrier contract sets a dispute window in days from the invoice date. The
`dispute_deadline` is `invoice_date + dispute_window_days`. A dispute must be filed on
or before that date or the recovery right expires. Cases with 7 or fewer days remaining
are marked `CRITICAL` and must be actioned first.

## Required Evidence Pack
Before filing, the analyst must confirm four evidence items: (1) invoice copy,
(2) signed bill of lading, (3) gate-out and empty-return logs, and (4) the carrier
contract tariff sheet. A case is eligible to file only when its evidence status is
`READY`.

## Gated Action
Only one write action is authorized: `ops_file_dispute(case_id, actor_id)`. It records an
immutable ledger row and flips the case status from `AT_RISK` to `FILED` inside a single
transaction. Never invoke it without an explicit case identifier from the user. Never
invent a case identifier. The default actor identifier is `adk-gemini-copilot`.
