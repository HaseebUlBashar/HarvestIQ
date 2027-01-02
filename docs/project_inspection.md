# HarvestIQ — Project Inspection Report (Week 2)

**Inspection Date:** 2027-01-02
**Repository Path:** `C:\Users\Rohan\Desktop\intern\HarvestIQ`
**Current Branch:** `main` (tracking `origin/main`, commit `6a561f6 Merge pull request #1 from HaseebUlBashar/task/environment-setup`)

---

## 1. Repository Structure (Before Week 2 Changes)

### Tracked Files (`git ls-files`)
- `.gitignore`
- `README.md`
- `check_environment.py`
- `requirements.txt`

### Untracked Files Present Before Automation
- `ata_quality_rules.md` (preserved as-is; appears to be an earlier draft with a missing leading `d` — canonical `data_quality_rules.md` is created separately)
- `scripts/inspect_client_data.py`
- `scripts/profile_client_data.py`
- `scripts/review_duplicates.py`
- `scripts/inspect_manual_duplicates.py`
- `scripts/trace_duplicate_source.py`
- `data/raw/` (12 monthly CSV files)
- `data/processed/` (4 CSV outputs from earlier scripts)

> **Important Git Tracking Check:** Zero raw or processed client data files are tracked in Git. However, prior to Week 2 updates, `.gitignore` did **not** exclude `data/`, `*.csv`, `*.parquet`, `*.duckdb`, or `.env.*`. This is addressed in `.gitignore` without modifying Git history.

---

## 2. Environment & Dependencies

- **OS:** Windows
- **Virtual Environment:** `.venv` (Python `3.11.6`)
- **Key Installed Libraries (from `requirements.txt`):**
  - `duckdb==2.0.1`
  - `polars==2.2.0`
  - `pandas==3.1.2`
  - `pandera==0.37.1`
  - `pyarrow==26.0.1`
  - `streamlit==1.69.0`
  - `pytest==9.2.0`

---

## 3. Existing Scripts Reviewed

| Script | Purpose | Key Finding / Limitation |
|---|---|---|
| `scripts/inspect_client_data.py` | Counts total rows, file-wise rows, column names, missing values, and repeated `TXN_NO` count using DuckDB | Read-only inspection; accurate baseline |
| `scripts/profile_client_data.py` | Profiles `TYPE`, `UNIT`, `VARIETY`, `GRADE`, `MARKET`, repeated `TXN_NO`, advance remarks, negative values | Read-only profiling; no output file generated |
| `scripts/review_duplicates.py` | Generates `duplicate_comparison_report.csv` comparing 7 fields across repeated `TXN_NO` groups | Missed `PARTY_NAME`, `UNIT`, `MARKET`, `PAY_DATE`, `REMARKS`, `ADVANCE_ADJ`, and PII columns; `COUNT(DISTINCT)` ignores `NULL`s |
| `scripts/inspect_manual_duplicates.py` | Generates `manual_duplicate_rows.csv` (53 rows / 26 groups) | Used same 7-field filter, so missed 1 group (`TV13093`) whose rows differ only in `PARTY_NAME` |
| `scripts/trace_duplicate_source.py` | Traces all 148 repeated `TXN_NO` rows to `SOURCE_FILE` and `SOURCE_LINE` (`duplicate_source_trace.csv`) | Correctly excludes `PARTY_NAME`, `MOBILE`, `PARTY_CODE`, `MEMBER_NO`; still includes `VILLAGE` |

All 5 existing scripts are preserved intact.

---

## 4. Existing Processed Outputs

| File | Rows | Notes |
|---|---|---|
| `data/processed/duplicate_txn_review.csv` | 148 | Does not include `PARTY_NAME`, `MOBILE`, `PARTY_CODE`, `MEMBER_NO` |
| `data/processed/duplicate_comparison_report.csv` | 73 | 47 `POTENTIAL_EXACT_DUPLICATE`, 26 `REQUIRES_MANUAL_REVIEW` (7-field comparison) |
| `data/processed/manual_duplicate_rows.csv` | 53 | 26 groups with differences across the 7 checked fields |
| `data/processed/duplicate_source_trace.csv` | 148 | Includes `SOURCE_FILE` and `SOURCE_LINE`; includes `VILLAGE` |

---

## 5. Recalculated Source Dataset Statistics (`data/raw/`)

- **Monthly CSV files:** 12 (`TVAG_areca_2025_12.csv` through `TVAG_areca_2026_11.csv`)
- **Total source records:** **3,578**
- **Business columns:** **18** (identical header order across all 12 files)
- **Columns:** `TXN_NO`, `TXN_DATE`, `TYPE`, `PARTY_CODE`, `PARTY_NAME`, `MOBILE`, `VILLAGE`, `VARIETY`, `GRADE`, `QTY`, `UNIT`, `RATE`, `AMOUNT`, `MARKET`, `PAY_DATE`, `REMARKS`, `MEMBER_NO`, `ADVANCE_ADJ`

### Monthly Row Counts

| File | Rows |
|---|---|
| `TVAG_areca_2025_12.csv` | 396 |
| `TVAG_areca_2026_01.csv` | 464 |
| `TVAG_areca_2026_02.csv` | 440 |
| `TVAG_areca_2026_03.csv` | 409 |
| `TVAG_areca_2026_04.csv` | 384 |
| `TVAG_areca_2026_05.csv` | 303 |
| `TVAG_areca_2026_06.csv` | 202 |
| `TVAG_areca_2026_07.csv` | 156 |
| `TVAG_areca_2026_08.csv` | 135 |
| `TVAG_areca_2026_09.csv` | 132 |
| `TVAG_areca_2026_10.csv` | 241 |
| `TVAG_areca_2026_11.csv` | 316 |
| **Total** | **3,578** |

### Missing Value Counts (Blank or Null)

| Column | Missing |
|---|---|
| `ADVANCE_ADJ` | 2,048 |
| `REMARKS` | 1,520 |
| `MEMBER_NO` | 1,518 |
| `MOBILE` | 944 |
| `MARKET` | 793 |
| `VILLAGE` | 478 |
| `PAY_DATE` | 264 |
| `PARTY_CODE` | 164 |
| All other 10 columns | 0 |

### Key Data Quality Findings Discovered During Inspection

1. **Repeated `TXN_NO` groups (full 18-column analysis):**
   - **73** repeated `TXN_NO` groups (**148** rows: 71 pairs + 2 triples: `TV12271`, `TV12834`).
   - **0** cross-file repeated `TXN_NO` groups.
   - **46** exact all-18-column identical groups (**93** rows).
   - **26** groups differing on `PARTY_NAME` + `QTY` (**53** rows; includes triple `TV12834`).
   - **1** group (`TV13093`, **2** rows) differing **only** on `PARTY_NAME` — missed by the earlier 7-field comparison!
   - All **27** groups differing on `PARTY_NAME` contain **exactly 1 row** with a `test` (19) or `demo` (8) marker in `PARTY_NAME` (details redacted for privacy).
2. **Invalid `PAY_DATE` calendar dates:** **7** rows (all in `TVAG_areca_2026_01.csv`) have impossible February 2026 dates (`2026-02-29`, `29-Feb-26`, `2026-02-30`, `30/02/26`).
3. **Backdated `PAY_DATE`:** **30** rows have `PAY_DATE < TXN_DATE`.
4. **Mixed date formats:** `TXN_DATE` (100% valid, range `2025-12-01` to `2026-11-30`, 0 month mismatches) and `PAY_DATE` use 4 formats (`YYYY-MM-DD`, `DD-MM-YYYY`, `DD/MM/YY`, `DD-MMM-YY`).
5. **Mixed rate bases:** `RATE < 1,000` (1,213 rows, likely Rs/Kg) and `RATE >= 10,000` (2,365 rows, likely Rs/Qtl); **0** rows fall in between.
6. **Mixed units:** `Qtl` (2,193), `Bag` (698), `Kg` (687). Empirical `AMOUNT/(QTY*RATE)` suggests ~65 kg/Bag, **NOT confirmed** by client.
7. **Amount arithmetic mismatches:** Even assuming Rs/Kg for `RATE < 1,000` and 65 kg/Bag, **117** rows (including **84** non-duplicate rows) deviate by >2% (patterns include `0.9×`, `0.1×`, `10×`).
8. **Missing `MEMBER_NO`:** All 478 sale-side rows lack `MEMBER_NO` (expected for buyers), while **1,040** purchase-side rows lack `MEMBER_NO` (including **355** rows labeled `Member supply`).
9. **Categorical variations:**
   - `TYPE` (6): `Kharidi`, `Purchase`, `Member supply`, `Sale`, `Tender Sale`, `SALE`.
   - `VARIETY` (11): `Saraku`, `Sarak`, `Bette`, `Betta`, `Gorabalu`, `Gora`, `Gorbalu`, `Rashi`, `Rasi`, `RASHI`, `Rashi Idi`.
   - `GRADE` (6): `Old`, `Previous year`, `Hale`, `Current`, `New`, `Hosa`.
   - `REMARKS` (5): blank (1,520), `fungus` (534), `chali` (513), `advance adj` (506), `moisture` (505). Note: `chali` appears in `REMARKS`, **not** `VARIETY`.
   - `ADVANCE_ADJ`: 1,530 positive values (529 formatted with commas), 2,048 blank.
10. **Negative / zero checks:** **0** rows have `QTY <= 0`, `RATE <= 0`, `AMOUNT <= 0`, or `ADVANCE_ADJ < 0`.
11. **Privacy:** `PARTY_NAME`, `MOBILE`, `PARTY_CODE`, `MEMBER_NO`, and `VILLAGE` contain sensitive farmer/party information and must never be logged, committed, or exposed in reports.

---

## 6. Next Week 2 Steps

1. Update `.gitignore` to exclude raw/processed data and local DB files.
2. Add `config/approved_rules.json` (all unapproved rules explicitly marked `approved: false`).
3. Create reproducible Week 2 modules for duplicate investigation, row classification, approved corrections, clean/pending/set-aside dataset export, 18-column & unit validation, final reconciliation, automated pipeline execution, and pytest tests.
4. Complete Week 2 documentation and client clarification list.
