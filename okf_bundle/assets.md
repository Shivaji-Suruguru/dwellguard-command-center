---
type: knowledge-base-index
title: DwellGuard Data Assets Index
description: Index of curated tables in the DwellGuard SQLite warehouse, recovery operations store, and policy context store.
---

# DwellGuard Data Assets

## Warehouse (read-only analytics) — `dwellguard_wh.db`
- [`dwellguard_wh.invoices`](./assets/sqlite/dwellguard_wh/invoices.md) — Audited D&D invoice lines: billed vs compliant amounts, overcharge, issue type, basis code, policy reference, and dispute deadline.
- [`dwellguard_wh.containers`](./assets/sqlite/dwellguard_wh/containers.md) — Container event timeline and dimensions: discharge, availability, gate-out, empty return, port closure, holiday weekend, customs hold, region, and business unit.
- [`dwellguard_wh.carrier_contracts`](./assets/sqlite/dwellguard_wh/carrier_contracts.md) — Contracted free days, per-diem rates, rate caps, dispute windows, and weekend/holiday exclusion flags per ocean carrier.
- [`dwellguard_wh.carriers`](./assets/sqlite/dwellguard_wh/carriers.md) — Carrier master: SCAC code, legal name, and headquarters.

## Recovery Operations (live, read-only except one gated action) — `dwellguard_ops.db`
- [`dwellguard_ops.recovery_cases`](./assets/sqlite/dwellguard_ops/recovery_cases.md) — Recovery case queue and history (`AT_RISK`, `FILED`, `RECOVERED`, `EXPIRED`) with expected recovery, deadlines, evidence pack, and recommended action.
- [`dwellguard_ops.recovery_actions`](./assets/sqlite/dwellguard_ops/recovery_actions.md) — Immutable recovery audit ledger; every row is a filed dispute with recovery amount, policy reference, actor, and timestamp.
- [`dwellguard_ops.ops_meta`](./assets/sqlite/dwellguard_ops/ops_meta.md) — Snapshot metadata (`as_of_date`, currency, minimum case threshold).

## Policy Context Set — `dwellguard_policy.db`
- [`dwellguard_policy.policy_chunks`](./assets/sqlite/dwellguard_policy/policy_chunks.md) — Section-level chunks of the governed policy markdown files, with an FTS5 full-text index (`policy_search_idx`).
