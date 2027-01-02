# HarvestIQ — Data Quality Decision Log

**Last Updated:** 2027-01-02
**Machine-Readable Config:** `config/approved_rules.json`
**Row-Level Duplicate Log:** `data/processed/duplicate_decision_log.csv` (148 rows across 73 groups)

---

## Status Summary

| Status | Count |
|---|---|
| Approved client rules active | **0** |
| Pending client confirmation | **16** |

> All pending rules remain **disabled** in code. Zero unapproved transformations or deletions have been applied.

---

## Decision Register

| Decision ID | Topic | Scope (Rows / Groups) | Current Status | Action Taken Now | Client Approval Ref |
|---|---|---|---|---|---|
| `DUP-01` | Exact 18-column duplicate `TXN_NO` rows | 46 groups / 93 rows | `pending_client_confirmation` | All rows retained & marked `pending_client_decision` | *(awaiting)* |
| `DUP-02` | Repeated `TXN_NO` rows with `test`/`demo` marker in `PARTY_NAME` | 27 groups / 55 rows (27 tagged) | `pending_client_confirmation` | All rows retained & marked `pending_client_decision` | *(awaiting)* |
| `UNIT-01` | `Bag` to `Kg`/`Qtl` conversion factor | 698 `Bag` rows | `pending_client_confirmation` | Original `QTY` and `UNIT` preserved; no conversion | *(awaiting)* |
| `RATE-01` | Mixed rate basis (`<1,000` vs `>=10,000`) | 1,213 / 2,365 rows | `pending_client_confirmation` | Original `RATE` preserved; documented for confirmation | *(awaiting)* |
| `DATE-01` | Standardize valid `TXN_DATE` & `PAY_DATE` to ISO `YYYY-MM-DD` | 3,578 rows (4 formats) | `pending_client_confirmation` | Raw strings preserved; parsed ISO copy stored separately | *(awaiting)* |
| `DATE-02` | Invalid Feb 29/30 2026 `PAY_DATE` values | 7 rows (`TVAG_areca_2026_01.csv`) | `pending_client_confirmation` | Flagged & marked `pending_client_decision` | *(awaiting)* |
| `DATE-03` | `PAY_DATE < TXN_DATE` | 30 rows | `pending_client_confirmation` | Flagged & marked `pending_client_decision` | *(awaiting)* |
| `AMT-01` | `AMOUNT` vs candidate `QTY × RATE` mismatch (>2%) | 117 rows (84 non-duplicate) | `pending_client_confirmation` | Flagged & marked `pending_client_decision` | *(awaiting)* |
| `CAT-01` | Standardize `TYPE` spellings & casing | 3,578 rows (6 variants) | `pending_client_confirmation` | Original `TYPE` preserved | *(awaiting)* |
| `CAT-02` | Standardize `VARIETY` aliases (incl. `Rashi Idi`) | 3,578 rows (11 variants) | `pending_client_confirmation` | Original `VARIETY` preserved | *(awaiting)* |
| `CAT-03` | Standardize `GRADE` English/Kannada aliases | 3,578 rows (6 variants) | `pending_client_confirmation` | Original `GRADE` preserved | *(awaiting)* |
| `REM-01` | `REMARKS = 'chali'` vs `VARIETY = 'Rashi'` | 513 rows | `pending_client_confirmation` | Informational flag recorded; `VARIETY` unchanged | *(awaiting)* |
| `ADV-01` | Advance-only handling (`QTY = 0` vs `advance adj`) | 0 zero-qty; 506 `advance adj`; 1,530 `ADVANCE_ADJ > 0` | `pending_client_confirmation` | Informational flag recorded; no rows set aside | *(awaiting)* |
| `MEM-01` | Blank `MEMBER_NO` on purchase-side rows | 1,040 rows (incl. 355 `Member supply`) | `pending_client_confirmation` | Flagged & marked `pending_client_decision` | *(awaiting)* |
| `MKT-01` | Blank `MARKET` on purchase-side rows | 793 rows | `pending_client_confirmation` | Flagged & marked `pending_client_decision` | *(awaiting)* |
| `Q4-24` | Applicability of Q4-24 assumptions | Extract-wide | `pending_client_confirmation` | Documented as unconfirmed assumption | *(awaiting)* |

---

## How to Record a Client Approval

When written approval arrives from the client or mentor:
1. Update the corresponding rule in `config/approved_rules.json` with:
   - `"approved": true`
   - `"client_approval_ref": "<email/ticket/doc reference>"`
   - Approved mapping/factor/policy value.
2. Add an entry here referencing the approval date, approver, and document ID.
3. Re-run `python scripts/run_week2_pipeline.py` and `python -m pytest -v`.
4. Confirm `data/processed/final_audit_report.json` reconciles cleanly and updates counts.
