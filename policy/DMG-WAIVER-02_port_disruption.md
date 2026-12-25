---
policy_ref: DMG-WAIVER-02
title: Port Disruption and Force Majeure Waiver
doc_type: waiver
verified: "2026-12-01"
---

# Port Disruption and Force Majeure Waiver (`DMG-WAIVER-02`)

## Rule
Chargeable days are waived when the terminal was closed, a port labour action or
weather event stopped operations, or customs placed a hold that was outside the
importer's control. The waiver applies to those specific days only and must be supported
by a terminal closure notice, port authority bulletin, or customs hold reference.

## Billing Error Pattern
`PORT_CLOSURE_WAIVER` occurs when the carrier billed days covered by a documented port
closure or force majeure event. The recoverable amount is the number of waived days
multiplied by the contract rate for the affected charge type.

## Evidence to Attach
Terminal or port authority closure notice, customs hold reference number, and the
container event timeline showing the affected days.
