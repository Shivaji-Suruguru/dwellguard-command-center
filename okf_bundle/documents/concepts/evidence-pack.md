---
type: concept
title: Evidence Pack & Filing Eligibility
description: What evidence is required before a D&D dispute can be filed, and the exact eligibility predicate enforced by ops_file_dispute and the SQLite trigger trg_recovery_actions_guard.
sources:
  - policy/DMG-POL-2026-02_dispute_filing.md
  - data/generate_dwellguard_data.py
verified: "2026-12-01"
---

# Concept: Evidence Pack & Filing Eligibility

**Required documents in every evidence pack (see `DMG-POL-2026-02`):**

1. **Invoice copy** — the carrier's billed amount and invoice ID.
2. **Bill of lading** — confirms the importing party and contract terms.
3. **Gate-out / empty-return log** — proves the demurrage and detention clocks.
4. **Tariff / contract sheet** — free days, rates, caps, `holiday_excluded`, dispute window.

**`ops_build_evidence_pack(case_id)` returns:** `evidence_pack_ref`, `evidence_status`, `eligible_to_file` (1/0), `case_status`, and a short evidence summary (snapshot-generated, e.g. `EV-2026-0090`).

**Eligibility predicate (must ALL hold — enforced twice):**
- `case_status = 'AT_RISK'`
- `evidence_status = 'READY'`
- `deadline_date >= (SELECT value FROM ops_meta WHERE key = 'as_of_date')`
- no existing row in `recovery_actions` for the `case_id`

**Enforced by:**
- `ops_file_dispute` SQL (`WHERE` predicates + `NOT EXISTS` + `RETURNING`), and
- SQLite trigger `trg_recovery_actions_guard` (`BEFORE INSERT`), with `trg_recovery_actions_apply` flipping the case to `FILED` in the same transaction.

**Snapshot (`2026-12-25`):** all 18 `AT_RISK` cases have `READY` evidence; 6 are deadline-critical. `ops_file_dispute` returns zero rows for closed, expired, missing, duplicate, or not-ready cases and writes nothing.
