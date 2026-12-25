---
type: table-context
title: dwellguard_policy.policy_chunks
description: Section-level chunks of the governed D&D policy markdown files with an FTS5 full-text index (policy_search_idx) for read-only policy search.
sources:
  - policy/DMG-POL-2026-01_recovery_charter.md
  - policy/DMG-POL-2026-03_kpi_guardrails.md
verified: "2026-12-01"
---

# Table Context: `dwellguard_policy.policy_chunks`

## Grain & Primary Key
- `policy_chunks`: one row per `(policy_ref, chunk_order)` section, split from `policy/*.md` on `## ` headings. Columns: `chunk_id`, `policy_ref`, `title`, `section`, `chunk_order`, `text`.
- `policy_docs`: one row per policy document with `full_text`.
- `policy_search_idx` (FTS5 virtual table, Porter stemming): `policy_ref UNINDEXED, title, section, text`.

## Verified SQL (Policy Search)
```sql
SELECT policy_ref, title, section,
       snippet(policy_search_idx, 3, '[', ']', '…', 28) AS excerpt
FROM policy_search_idx
WHERE policy_search_idx MATCH ?
ORDER BY rank
LIMIT 8;
```

## Notes
- The markdown files in `policy/` are the source of truth; `data/generate_dwellguard_data.py` rebuilds this database from them.
- Use short keyword queries (`holiday exclusion`, `detention clock`, `rate cap`, `dispute deadline`).
