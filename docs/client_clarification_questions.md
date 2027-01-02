# HarvestIQ — Client Clarification Questions

Please confirm each item in writing so we can finalize classification of the **2,108 pending rows** and enable approved transformations in `config/approved_rules.json`.

*(No farmer names, mobile numbers, codes, or villages are included below.)*

---

1. **Exact Duplicate Transactions (`DUP-01` — 46 groups, 93 rows):**
   All 18 columns match identically (including triple `TV12271` in May 2026). Should we keep 1 record per `TXN_NO` and mark the extra copies `set_aside` with reason `"exact duplicate entry"`?

2. **Test / Demo Tagged Repeated Transactions (`DUP-02` — 27 groups, 55 rows):**
   In 27 repeated `TXN_NO` groups (26 with differing `QTY`, plus `TV13093` differing only in `PARTY_NAME`), exactly one row carries a `test` or `demo` tag in `PARTY_NAME`. Should tagged rows be `set_aside` and untagged rows retained? *(Including triple `TV12834` in Sep 2026: 2 untagged rows with `QTY=5` and 1 tagged row with `QTY=1`.)*

3. **Bag-to-Kg Conversion Factor (`UNIT-01` — 698 rows):**
   Observed `AMOUNT / (QTY × RATE)` ratios suggest **~65 kg per Bag**. Is there a single official kg/Bag factor across all varieties/grades, or should `Bag` quantities stay unconverted?

4. **Mixed Rate Basis (`RATE-01` — 1,213 vs 2,365 rows):**
   1,213 rows have `RATE < 1,000` (looks like ₹/Kg) and 2,365 rows have `RATE ≥ 10,000` (looks like ₹/Qtl), with zero values in between. May we standardize an analytical `RATE_PER_QTL` column (multiplying `< 1,000` by 100) while preserving the raw `RATE`?

5. **Invalid `PAY_DATE` Values (`DATE-02` — 7 rows):**
   Seven rows in `TVAG_areca_2026_01.csv` contain impossible February 2026 dates (`2026-02-29`, `29-Feb-26`, `2026-02-30`, `30/02/26`). Should these be corrected to specific dates, set to `2026-02-28`, or left blank pending accounting review?

6. **Backdated Payments (`DATE-03` — 30 rows):**
   Thirty rows have `PAY_DATE < TXN_DATE`. Are these valid advance payments, or data-entry errors?

7. **Amount Reconciliation Mismatches (`AMT-01` — 117 rows, 84 non-duplicate):**
   Under candidate unit/rate assumptions, 117 rows deviate by >2% (common ratios: `0.9×`, `0.1×`, `10×`). Do `0.9×` rows reflect 10% deductions/commissions, and are `0.1×`/`10×` rows decimal/zero typos?

8. **Date Format Standardization (`DATE-01`):**
   Confirm that all `DD/MM/YY` dates use day-first format (consistent with the Dec 2025 – Nov 2026 filenames) and that ISO `YYYY-MM-DD` is approved for standardized outputs.

9. **Transaction Type, Variety & Grade Mappings (`CAT-01`, `CAT-02`, `CAT-03`):**
   - `TYPE`: Confirm grouping of `Kharidi`, `Purchase`, `Member supply` (purchase-side) vs `Sale`, `Tender Sale`, `SALE` (sale-side).
   - `VARIETY`: Confirm spelling standardization (`Sarak`→`Saraku`, `Betta`→`Bette`, `Gora`/`Gorbalu`→`Gorabalu`, `Rasi`/`RASHI`→`Rashi`), and whether `Rashi Idi` maps to `Rashi` or stays separate.
   - `GRADE`: Confirm Kannada/English mapping (`Hale` / `Previous year` → `Old`; `Hosa` / `Current` → `New`).

10. **`chali` Remark (`REM-01` — 513 rows):**
    `chali` appears in `REMARKS`, not `VARIETY`. Should `VARIETY` remain untouched, or should rows with `REMARKS = 'chali'` be mapped to `Rashi`?

11. **Advance-Only Policy (`ADV-01`):**
    No rows in the 12 CSVs have `QTY = 0`. However, 506 rows have `REMARKS = 'advance adj'` and 1,530 rows have positive `ADVANCE_ADJ` (all with `QTY > 0`). Should any of these be `set_aside`, or are they legitimate supply transactions with advance adjustments?

12. **Non-Member Supply Policy (`MEM-01` — 1,040 purchase-side rows):**
    1,040 purchase-side rows lack `MEMBER_NO` (including **355** rows with `TYPE = 'Member supply'`). Does blank `MEMBER_NO` mean a non-member supplier (to exclude from member KPIs), or simply a missing ID?

13. **Missing `MARKET` (`MKT-01` — 793 purchase-side rows):**
    Should blank `MARKET` values be kept as `Unknown / Unspecified`, backfilled from branch/party records, or excluded from market-level analytics?

14. **`Q4-24` Assumptions:**
    Do the Q4-24 assumptions referenced in earlier notes apply to this December 2025 – November 2026 extract, and if so, please share the exact written assumption text?
