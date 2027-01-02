# HarvestIQ — Data Quality Rules

**Dataset:** TVAG Arecanut Cooperative monthly CSV extracts (December 2025 – November 2026)
**Files:** 12 monthly CSVs | **Records:** 3,578 | **Business Columns:** 18
**Rule Config Source of Truth:** `config/approved_rules.json`

> **Governance Rule:** Only rules with `"approved": true` and a written `"client_approval_ref"` in `config/approved_rules.json` are executed automatically. Unconfirmed items remain `pending_client_confirmation` and never silently mutate or delete source data.

---

## A. Confirmed Client / Assignment Instructions

1. **Non-destructive raw data:** Original CSV files in `data/raw/` must never be edited or overwritten.
2. **Every source row accounted for:** Each row must receive a unique audit identity (`SOURCE_FILE`, `SOURCE_LINE`) and `ORIGINAL_ROW_HASH`, with zero silent row loss.
3. **Final row status labels:** Every resolved row receives exactly one final status:
   - `loaded`
   - `loaded_with_stated_correction`
   - `set_aside` (written reason required)
4. **Pending-decision transparency:** Rows blocked by unapproved business decisions use the intermediate workflow status `pending_client_decision` and are held separately in `data/processed/pending_review_rows.csv` until written client approval is recorded.
5. **No unapproved assumptions:**
   - Do **not** auto-delete repeated `TXN_NO` rows.
   - Do **not** assume `QTY = 1` is incorrect.
   - Do **not** automatically keep the larger quantity or sum repeated quantities.
   - Do **not** assume a fixed `Bag` → `Kg` conversion factor.
6. **Privacy protection:** Never expose `PARTY_NAME`, `MOBILE`, `PARTY_CODE`, `MEMBER_NO`, or `VILLAGE` in logs, validation reports, clean analytical outputs, documentation, or Git commits.
7. **Manual Git control:** Raw data and sensitive processed outputs must be gitignored and never committed.

---

## B. Data Observations (Verified From Source Data)

| Area | Verified Observation |
|---|---|
| Source volume | 12 monthly CSVs, 3,578 total rows, identical 18-column header |
| Missing `TXN_NO` / `PARTY_NAME` | 0 rows |
| Repeated `TXN_NO` groups | 73 groups (148 rows: 71 pairs, 2 triples `TV12271` & `TV12834`); 0 cross-file repeats |
| Exact 18-col duplicates | 46 groups (93 rows) |
| `PARTY_NAME` + `QTY` differences | 26 groups (53 rows); 1 row per group carries a `test`/`demo` marker in `PARTY_NAME` |
| `PARTY_NAME`-only difference | 1 group (`TV13093`, 2 rows); 1 row carries a `test`/`demo` marker in `PARTY_NAME` |
| Test/demo markers | 27 rows total (`test`: 19, `demo`: 8), all inside repeated `TXN_NO` groups |
| `TXN_DATE` validity | 3,578/3,578 valid, range `2025-12-01` to `2026-11-30`, 0 month mismatches; 4 mixed formats |
| `PAY_DATE` validity | 264 blank, **7 invalid Feb 2026 calendar dates** (all in `TVAG_areca_2026_01.csv`), **30 rows with `PAY_DATE < TXN_DATE`** |
| `TYPE` variants (6) | `Kharidi` (1,039), `Purchase` (1,033), `Member supply` (1,028), `Sale` (169), `Tender Sale` (157), `SALE` (152) |
| `VARIETY` variants (11) | `Saraku`, `Sarak`, `Bette`, `Betta`, `Gorabalu`, `Gora`, `Gorbalu`, `Rashi`, `Rasi`, `RASHI`, `Rashi Idi` |
| `GRADE` variants (6) | `Old`, `Previous year`, `Hale`, `Current`, `New`, `Hosa` |
| `UNIT` values (3) | `Qtl` (2,193), `Bag` (698), `Kg` (687) |
| `RATE` distribution | `RATE < 1,000`: 1,213 rows (likely Rs/Kg); `RATE >= 10,000`: 2,365 rows (likely Rs/Qtl); 0 in between |
| `AMOUNT` arithmetic | 117 rows (84 non-duplicate) deviate >2% even under candidate Rs/Kg & 65 kg/Bag assumptions (ratios include `0.9x`, `0.1x`, `10x`) |
| `MARKET` missing | 793 purchase-side rows blank; 0 sale-side rows blank |
| `MEMBER_NO` missing | 478 sale-side rows blank; **1,040 purchase-side rows blank** (including 355 `Member supply` rows) |
| `REMARKS` values (5) | Blank (1,520), `fungus` (534), `chali` (513), `advance adj` (506), `moisture` (505) |
| `ADVANCE_ADJ` | 2,048 blank, 1,530 positive (529 formatted with commas), 0 negative |
| `QTY <= 0`, `RATE <= 0`, `AMOUNT <= 0` | 0 rows |

---

## C. Proposed Corrections Requiring Written Client Approval

*(All disabled in `config/approved_rules.json` until approved.)*

1. **`DUP-01` — Exact 18-col duplicates (46 groups / 93 rows):** Keep one canonical row per group and mark extra copies `set_aside` with written reason.
2. **`DUP-02` — Test/demo-tagged repeated `TXN_NO` (27 groups / 55 rows):** Confirm whether the `test`/`demo`-tagged copy should be `set_aside` and the untagged copy retained.
3. **`UNIT-01` — Bag conversion factor (698 rows):** Empirical ratios suggest ~65 kg/Bag. Confirm official weight per Bag (or lot-specific weights) before converting.
4. **`RATE-01` — Rate basis standardization (1,213 vs 2,365 rows):** Confirm whether `RATE < 1,000` is Rs/Kg and standardize analytical rate to Rs/Qtl while preserving raw `RATE`.
5. **`DATE-01` — Date standardization:** Standardize valid `TXN_DATE` and `PAY_DATE` strings to ISO `YYYY-MM-DD` (confirm DD/MM/YY convention).
6. **`CAT-01` — `TYPE` mapping:** Confirm canonical mapping (e.g., `Kharidi`/`Purchase`/`Member supply` vs `Sale`/`Tender Sale`/`SALE`).
7. **`CAT-02` — `VARIETY` mapping:** Confirm spelling aliases and whether `Rashi Idi` maps to `Rashi`.
8. **`CAT-03` — `GRADE` mapping:** Confirm English/Kannada equivalence (`Hale` = `Old`/`Previous year`; `Hosa` = `New`/`Current`).

---

## D. Unresolved Client Questions

Previously discussed items are **not** confirmed rules until written client sign-off is provided:

- **`ADV-01` (Advance without supply):** No rows have `QTY = 0`. Clarify whether `REMARKS = 'advance adj'` (506 rows) or `ADVANCE_ADJ > 0` (1,530 rows) should be handled specially, or whether advance-only rows exist in another extract.
- **`MEM-01` (Non-member supplies):** Clarify whether blank `MEMBER_NO` on 1,040 purchase-side rows (including 355 labeled `Member supply`) indicates non-member supplies to exclude from member-specific metrics.
- **`REM-01` (Chali):** `chali` appears in `REMARKS` (513 rows), not `VARIETY`. Confirm whether those rows should remap `VARIETY` to `Rashi` or keep original `VARIETY`.
- **`DATE-02` & `DATE-03`:** Provide corrected dates for the 7 impossible February 2026 `PAY_DATE` values and clarify the 30 rows with `PAY_DATE < TXN_DATE`.
- **`AMT-01`:** Explain the 117 rows where `AMOUNT` deviates >2% from candidate `QTY × RATE` (e.g., 10% deductions, extra/missing zeros).
- **`MKT-01`:** Confirm handling for 793 blank `MARKET` values on purchase-side rows.
- **`Q4-24`:** Confirm whether Q4-24 assumptions referenced in earlier discussions apply to this Dec 2025 – Nov 2026 extract.

See [docs/client_clarification_questions.md](docs/client_clarification_questions.md) for the concise questionnaire ready to send to the client.
