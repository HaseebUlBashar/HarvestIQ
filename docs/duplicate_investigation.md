# HarvestIQ — Duplicate Investigation Report (Week 2)

**Script:** `scripts/investigate_duplicates.py`
**Outputs (PII-Safe, Gitignored):**
- `data/processed/duplicate_investigation_report.csv` (73 group rows)
- `data/processed/duplicate_decision_log.csv` (148 row-level entries)

---

## 1. Improvement Over Earlier 7-Field Review

The earlier `scripts/review_duplicates.py` checked only 7 columns (`TXN_DATE`, `TYPE`, `VARIETY`, `GRADE`, `QTY`, `RATE`, `AMOUNT`), reporting **47** potential exact duplicates and **26** manual review groups.

`scripts/investigate_duplicates.py` compares **all 18 columns** (trimmed string equality + parsed date/number checks) without exposing PII:

| Category | Groups | Rows | Details |
|---|---:|---:|---|
| `EXACT_18COL_DUPLICATE` | **46** | **93** | 45 pairs + 1 triple (`TV12271` in `TVAG_areca_2026_05.csv`: lines 88, 180, 256) |
| `DIFF_PARTY_NAME_AND_QTY` | **26** | **53** | 25 pairs + 1 triple (`TV12834` in `TVAG_areca_2026_09.csv`: lines 93, 104, 121) |
| `DIFF_PARTY_NAME_ONLY` | **1** | **2** | `TV13093` in `TVAG_areca_2026_10.csv` (lines 3 & 92, both `QTY = 1`) — **missed by 7-field review** |
| **Total** | **73** | **148** | **0 cross-file repeats** |

---

## 2. Key Findings

- **No cross-file duplicates:** Every repeated `TXN_NO` group occurs strictly within a single monthly CSV file.
- **Test/Demo markers:** In **all 27** groups that differ on `PARTY_NAME`, **exactly one row** contains a `test` (19) or `demo` (8) marker in `PARTY_NAME` (raw names are redacted).
- **`QTY = 1` caution:** Although 283 total rows have `QTY = 1`, **249** are standalone non-duplicate transactions (only 3 of those fail candidate amount checks). Therefore, **`QTY = 1` is NOT automatically invalid**.
- **Triple groups:**
  - `TV12271` (`TVAG_areca_2026_05.csv`, lines 88, 180, 256): all 3 rows identical across all 18 columns.
  - `TV12834` (`TVAG_areca_2026_09.csv`, lines 93, 104, 121): lines 93 and 121 have `QTY = 5` (identical untagged rows); line 104 has `QTY = 1` and a test/demo marker.
- **Non-TXN duplicate check:** **0** groups share the same business signature (`TXN_DATE`, `TYPE`, `VARIETY`, `GRADE`, `QTY`, `UNIT`, `RATE`, `AMOUNT`) under different `TXN_NO` values.

---

## 3. Governance Action Taken

- **Zero** repeated records were deleted, summed, or auto-classified as final.
- All **73 groups (148 rows)** are recorded in `duplicate_decision_log.csv` with `DECISION = PENDING_CLIENT_DECISION`, `CLIENT_CONFIRMATION_REQUIRED = YES`, and `FINAL_STATUS = pending_client_decision`.
- Source traceability (`SOURCE_FILE`, `SOURCE_LINE`, `DUPLICATE_GROUP_ID`) is preserved for every row.
