---
type: knowledge-base
title: Analyst KPI Definitions and Guardrails (DMG-POL-2026-03)
description: Official KPI dictionary and five guardrails every AI recovery agent must follow.
sources:
  - policy/DMG-POL-2026-03_kpi_guardrails.md
verified: "2026-12-01"
---

# Policy: Analyst KPI Definitions and Guardrails (`DMG-POL-2026-03`)

## KPI Dictionary
- **Audit Scope (Billed)** = `SUM(billed_amount_usd)` across all audited invoices.
- **Identified Leakage** = `SUM(overcharge_usd)`; leakage rate = Identified Leakage / Audit Scope.
- **Recoverable Now** = expected recovery on open `AT_RISK` cases with a live deadline.
- **Recovery Secured** = amount on filed disputes in the recovery ledger; rises the moment a dispute is filed through the gated action.
- **Days to Deadline** = `dispute_deadline - as_of_date`.

## Guardrails for AI Agents
1. Ground every number in a tool result; never estimate or recall figures from memory.
2. Cite the governing policy reference(s) when explaining a recovery position.
3. Use plain business English; translate internal codes such as `AT_RISK` or `BASIS-FREETIME`.
4. The only write-capable tool is `ops_file_dispute`; require an explicit case id and follow with updated KPIs.
5. If asked to file without a case id, list open cases and ask which one to file.
