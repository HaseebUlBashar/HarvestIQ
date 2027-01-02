# HarvestIQ — Final Audit Summary (Week 2)

**Audit Script:** `scripts/final_audit.py`
**Outputs (PII-Safe, Gitignored):**
- `data/processed/final_audit_report.json`
- `data/processed/final_audit_report.csv`

---

## 1. Reconciliation Results

| Metric | Value | Status |
|---|---:|---|
| Source files (`data/raw/*.csv`) | 12 | PASS |
| Actual source rows | 3,578 | INFO |
| Unique source identities | 3,578 | PASS |
| Unique audit identities | 3,578 | PASS |
| Duplicate audit identities | 0 | PASS |
| Missing from audit | 0 | PASS |
| Extra in audit | 0 | PASS |
| `loaded` rows | 1,470 | INFO |
| `loaded_with_stated_correction` rows | 0 | INFO (0 approved rules active) |
| `set_aside` rows | 0 | PASS (0 approved exclusions active; 0 missing reasons) |
| `pending_client_decision` rows | 2,108 | PENDING |
| `cleaned_transactions.csv` rows | 1,470 | PASS (= loaded + corrected) |
| `pending_review_rows.csv` rows | 2,108 | PASS (= pending) |
| `set_aside_rows.csv` rows | 0 | PASS (= set_aside) |
| Source-to-audit reconciled | `true` | **PASS** |
| Audit-to-outputs reconciled | `true` | **PASS** |
| All rows finally classified | `false` | **PENDING** |
| **Overall status** | **`PARTIAL_PENDING_CLIENT_DECISIONS`** | **Honest partial status** |

---

## 2. Why Status Is `PARTIAL_PENDING_CLIENT_DECISIONS`

All technical automation, validation, reconciliation, privacy redaction, and tests are implemented and verified. However, **2,108 rows** carry one or more unresolved business-rule blockers requiring written client approval (rows may trigger multiple blockers):

- `MEM-01_non_member_supply_policy`: 1,040 rows
- `MKT-01_missing_market_policy`: 793 rows
- `UNIT-01_bag_to_kg_conversion`: 698 rows
- `DUP-01_repeated_txn_no`: 121 rows (untagged)
- `DUP-02_test_demo_tagged_duplicates`: 27 rows (`test`/`demo` tagged)
- `AMT-01_amount_reconciliation`: 117 rows
- `DATE-03_pay_date_before_txn_date`: 30 rows
- `DATE-02_invalid_pay_date`: 7 rows

In addition, two informational flags are tracked without blocking otherwise clean rows:
- `REM-01_chali_handling`: 513 rows
- `ADV-01_advance_only_policy`: 506 rows

---

## 3. Automated Testing Summary

`python -m pytest -v` → **12 passed, 1 skipped** (in `2.96s`).
`test_13_all_rows_finally_classified_gate` is intentionally **SKIPPED** until the 2,108 pending rows receive written client rule approvals.
