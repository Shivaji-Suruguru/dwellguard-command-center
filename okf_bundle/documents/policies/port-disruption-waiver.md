---
type: knowledge-base
title: Port Disruption and Force Majeure Waiver (DMG-WAIVER-02)
description: Chargeable days covered by documented port closures, force majeure events, or out-of-control customs holds are waived.
sources:
  - policy/DMG-WAIVER-02_port_disruption.md
verified: "2026-12-01"
---

# Policy: Port Disruption and Force Majeure Waiver (`DMG-WAIVER-02`)

## Rule
Chargeable days are waived when the terminal was closed, a port labour action or weather event stopped operations, or customs placed a hold outside the importer's control. The waiver applies only to those specific days and must be supported by a terminal closure notice, port authority bulletin, or customs hold reference.

## Error Pattern
`PORT_CLOSURE_WAIVER` (`BASIS-WAIVER`) — billed days covered by a documented closure or force majeure event. Recoverable amount = waived days × contract rate for the affected charge type, capped at billed amount.

## Evidence
Terminal or port authority closure notice, customs hold reference number, and the container event timeline showing the affected days.
