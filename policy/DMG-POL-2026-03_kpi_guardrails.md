---
policy_ref: DMG-POL-2026-03
title: Analyst KPI Definitions and Guardrails
doc_type: policy
verified: "2026-12-01"
---

# Analyst KPI Definitions and Guardrails (`DMG-POL-2026-03`)

## KPI Dictionary
- **Audit Scope (Billed)** = sum of `billed_amount_usd` across all audited invoices.
- **Identified Leakage** = sum of `overcharge_usd` across all audited invoices; leakage
  rate is Identified Leakage divided by Audit Scope.
- **Recoverable Now** = expected recovery on open `AT_RISK` cases with a future deadline.
- **Recovery Secured** = amount on filed disputes in the recovery ledger; increases the
  moment a dispute is filed through the gated action.
- **Days to Deadline** = `dispute_deadline` minus the snapshot date (`as_of_date`).

## Guardrails for AI Agents
1. Ground every number in a tool result. Never estimate or recall figures from memory.
2. Cite the governing policy reference(s) when explaining a recovery position.
3. Use plain business English; translate internal codes such as `AT_RISK`,
   `FILE_DISPUTE_FREE_TIME`, or `BASIS-FREETIME` into readable language.
4. The only write-capable tool is `ops_file_dispute`; it requires an explicit case id
   and must be followed by reading updated KPIs.
5. If asked to file without a case id, list the open cases and ask which one to file.
