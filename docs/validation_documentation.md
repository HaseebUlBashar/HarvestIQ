# HarvestIQ — Column & Quantity Validation Documentation

**Script:** `scripts/validate_client_data.py`
**Outputs (PII-Safe, Gitignored):**
- `data/processed/column_validation_report.csv` (46 checks across 18/18 columns)
- `data/processed/quantity_validation_report.csv` (unit-level summary & conversion readiness)
- `data/processed/validation_summary.json`

---

## 1. Validation Summary

- **Columns validated:** **18 / 18**
- **Total explicit checks:** **46**
  - **PASS:** 25
  - **FAIL:** 7 (2,162 total failure instances across non-exclusive checks)
  - **PENDING_RULE:** 7
  - **INFO:** 7 (optional missing fields not treated as invalid without a business rule)
- **PII exposed:** `False` (zero raw names, mobile numbers, party codes, member numbers, or villages)

---

## 2. Failed Checks Requiring Client Review

| Column | Rule | Failures | Severity | Summary |
|---|---|---:|---|---|
| `TXN_NO` | `no_repeated_txn_no` | 148 | HIGH | 73 repeated groups; awaiting `DUP-01` / `DUP-02` |
| `PARTY_NAME` | `no_test_or_demo_markers` | 27 | HIGH | 19 `test` + 8 `demo` markers (raw names redacted) |
| `AMOUNT` | `reconciles_with_qty_and_rate_within_2pct` | 117 | HIGH | Deviations >2% from candidate `QTY × RATE` (ratios include `0.9×`, `0.1×`, `10×`) |
| `MARKET` | `missing_market_policy_review` | 793 | MEDIUM | Blank `MARKET` on purchase-side rows (`MKT-01`) |
| `PAY_DATE` | `valid_calendar_date` | 7 | HIGH | Impossible Feb 29/30 2026 dates in `TVAG_areca_2026_01.csv` (`DATE-02`) |
| `PAY_DATE` | `on_or_after_txn_date` | 30 | MEDIUM | `PAY_DATE < TXN_DATE` (`DATE-03`) |
| `MEMBER_NO` | `missing_on_purchase_side_review` | 1,040 | MEDIUM | Purchase-side rows lacking `MEMBER_NO`, incl. 355 `Member supply` (`MEM-01`) |

---

## 3. Checks Pending Client Rule Definitions (`PENDING_RULE`)

- `TXN_DATE` — `single_standardized_format` (4 formats observed; `DATE-01`)
- `TYPE` — `standardized_casing_and_aliases` (6 variants; `CAT-01`)
- `VARIETY` — `standardized_aliases` (11 variants; `CAT-02`)
- `GRADE` — `standardized_aliases` (6 variants; `CAT-03`)
- `UNIT` — `bag_conversion_factor_approved` (698 `Bag` rows; `UNIT-01`)
- `RATE` — `single_rate_basis` (1,213 rows `< 1,000` vs 2,365 rows `>= 10,000`; `RATE-01`)
- `REMARKS` — `chali_mapping_confirmation` (513 `chali` rows; `REM-01`)

---

## 4. Quantity & Unit Validation (`quantity_validation_report.csv`)

| Unit | Rows | Min Qty | Max Qty | `QTY = 1` | `RATE < 1,000` | `RATE >= 10,000` | Approved Kg Factor | Status |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `Bag` | 698 | 1.0 | 346.15 | 9 | 247 | 451 | *(none)* | `UNRESOLVED_AWAITING_CLIENT_APPROVAL` |
| `Kg` | 687 | 1.0 | 22,500.0 | 5 | 223 | 464 | `1` | `NATIVE_KG` |
| `Qtl` | 2,193 | 1.0 | 225.0 | 269 | 743 | 1,450 | `100` | `STANDARD_METRIC_1QTL_EQ_100KG` |

> **Important:** Raw quantities across `Bag`, `Kg`, and `Qtl` are **never** combined. `Bag` quantities remain unconverted until the client approves a conversion factor in writing.
