---
policy_ref: DMG-RULE-15
title: Tiered Per-Diem Rate Cap Rule
doc_type: rule
verified: "2026-12-01"
---

# Tiered Per-Diem Rate Cap Rule (`DMG-RULE-15`)

## Rule
The per-diem rate on an invoice may never exceed the rate in the carrier's effective
contract for that container type and charge type. Premium or peak-season uplift is not
permitted for D&D charges. When a contract contains a tiered rate cap, the cap is the
maximum billable rate per day.

## Billing Error Pattern
`RATE_CAP_BREACH` occurs when the invoice applies a per-diem rate above the contract
rate. The recoverable amount is `chargeable_days * (billed_rate - contract_rate)`,
capped at the billed amount.

## Evidence to Attach
Signed carrier tariff sheet or contract rate annex, invoice line detail showing the
applied rate, and the chargeable-day calculation.
