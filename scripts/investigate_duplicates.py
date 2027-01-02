"""Phase 2: Comprehensive 18-column duplicate investigation (PII-safe)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from common import (
    BUSINESS_COLUMNS,
    PII_COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
    detect_test_demo_marker,
    norm_str,
    parse_date_strict,
    parse_number_strict,
    read_all_source_rows,
    write_csv,
)


INVESTIGATION_FIELDS = [
    "DUPLICATE_GROUP_ID",
    "TXN_NO",
    "GROUP_SIZE",
    "CROSS_FILE_REPEAT",
    "SOURCE_FILES",
    "SOURCE_LINES",
    "EXACT_ALL_18_COLS_MATCH",
    "DIFF_COLUMNS",
    "HAS_TEST_DEMO_MARKER",
    "MARKER_ROWS_COUNT",
    "HAS_QTY_EQ_1",
    "REVIEW_CATEGORY",
    "PROPOSED_ACTION",
    "CLIENT_CONFIRMATION_REQUIRED",
    "NOTES",
]

DECISION_LOG_FIELDS = [
    "TXN_NO",
    "SOURCE_FILE",
    "SOURCE_LINE",
    "DUPLICATE_GROUP_ID",
    "REVIEW_CATEGORY",
    "DECISION",
    "REASON",
    "CLIENT_CONFIRMATION_REQUIRED",
    "FINAL_STATUS",
]


def _classify_group(records: list[dict[str, Any]]) -> dict[str, Any]:
    diff_cols: list[str] = []
    parsed_diff_cols: list[str] = []

    for col in BUSINESS_COLUMNS:
        raw_vals = {norm_str(rec["raw"].get(col)) for rec in records}
        if len(raw_vals) > 1:
            diff_cols.append(col)
            if col in ("TXN_DATE", "PAY_DATE"):
                pvals = {str(parse_date_strict(rec["raw"].get(col))[0]) for rec in records}
                if len(pvals) > 1:
                    parsed_diff_cols.append(col)
            elif col in ("QTY", "RATE", "AMOUNT", "ADVANCE_ADJ"):
                pvals = {str(parse_number_strict(rec["raw"].get(col))[0]) for rec in records}
                if len(pvals) > 1:
                    parsed_diff_cols.append(col)
            else:
                parsed_diff_cols.append(col)

    files = sorted({rec["SOURCE_FILE"] for rec in records})
    cross_file = len(files) > 1
    exact_18 = len(diff_cols) == 0

    marker_flags = [detect_test_demo_marker(rec["raw"]) for rec in records]
    marker_count = sum(1 for flag, _ in marker_flags if flag)
    has_qty_1 = any(parse_number_strict(rec["raw"].get("QTY"))[0] == 1.0 for rec in records)

    if exact_18:
        review_category = "EXACT_18COL_DUPLICATE"
        proposed_action = "pending_confirm_keep_one_set_aside_extra"
        notes = (
            f"All 18 columns match identically across {len(records)} rows "
            f"({'cross-file' if cross_file else 'same file'}). Do not auto-delete."
        )
    elif not parsed_diff_cols:
        review_category = "FORMAT_ONLY_DIFFERENCE"
        proposed_action = "pending_confirm_format_equivalence"
        notes = f"Differs only in formatting on {','.join(diff_cols)}."
    elif parsed_diff_cols == ["PARTY_NAME", "QTY"]:
        review_category = "DIFF_PARTY_NAME_AND_QTY"
        proposed_action = "pending_manual_client_review"
        notes = (
            f"Differs on PARTY_NAME (redacted) and QTY; {marker_count} row(s) carry "
            "a test/demo marker. Do not assume QTY=1 is wrong without approval."
        )
    elif parsed_diff_cols == ["PARTY_NAME"]:
        review_category = "DIFF_PARTY_NAME_ONLY"
        proposed_action = "pending_manual_client_review"
        notes = (
            f"Differs on PARTY_NAME (redacted) only; {marker_count} row(s) carry "
            "a test/demo marker (missed by 7-field comparison)."
        )
    else:
        safe_diff = [
            f"{c}(redacted)" if c in PII_COLUMNS else c for c in parsed_diff_cols
        ]
        review_category = "DIFF_MULTIPLE_FIELDS"
        proposed_action = "pending_manual_client_review"
        notes = f"Differs on: {', '.join(safe_diff)}."

    return {
        "files": files,
        "cross_file": cross_file,
        "exact_18": exact_18,
        "diff_cols": diff_cols,
        "marker_flags": marker_flags,
        "marker_count": marker_count,
        "has_qty_1": has_qty_1,
        "review_category": review_category,
        "proposed_action": proposed_action,
        "notes": notes,
    }


def run_duplicate_investigation(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Run full 18-column duplicate investigation and write PII-safe reports."""
    out_dir = output_dir or PROCESSED_DIR
    records = read_all_source_rows(raw_dir or RAW_DIR)

    by_txn: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in records:
        if rec["TXN_NO"]:
            by_txn[rec["TXN_NO"]].append(rec)

    group_rows: list[dict[str, Any]] = []
    decision_rows: list[dict[str, Any]] = []
    category_counts: dict[str, int] = defaultdict(int)
    cross_file_groups = 0

    dup_txns = sorted(txn for txn, recs in by_txn.items() if len(recs) > 1)
    for idx, txn_no in enumerate(dup_txns, start=1):
        group_id = f"DUPG_{idx:03d}"
        recs = sorted(by_txn[txn_no], key=lambda r: (r["SOURCE_FILE"], r["SOURCE_LINE"]))
        info = _classify_group(recs)
        category_counts[info["review_category"]] += 1
        if info["cross_file"]:
            cross_file_groups += 1

        safe_diff_cols = [
            f"{c}(redacted)" if c in PII_COLUMNS else c for c in info["diff_cols"]
        ]
        group_rows.append(
            {
                "DUPLICATE_GROUP_ID": group_id,
                "TXN_NO": txn_no,
                "GROUP_SIZE": len(recs),
                "CROSS_FILE_REPEAT": "YES" if info["cross_file"] else "NO",
                "SOURCE_FILES": ";".join(info["files"]),
                "SOURCE_LINES": ";".join(str(r["SOURCE_LINE"]) for r in recs),
                "EXACT_ALL_18_COLS_MATCH": "YES" if info["exact_18"] else "NO",
                "DIFF_COLUMNS": ";".join(safe_diff_cols),
                "HAS_TEST_DEMO_MARKER": "YES" if info["marker_count"] > 0 else "NO",
                "MARKER_ROWS_COUNT": info["marker_count"],
                "HAS_QTY_EQ_1": "YES" if info["has_qty_1"] else "NO",
                "REVIEW_CATEGORY": info["review_category"],
                "PROPOSED_ACTION": info["proposed_action"],
                "CLIENT_CONFIRMATION_REQUIRED": "YES",
                "NOTES": info["notes"],
            }
        )

        for rec, (has_marker, marker_info) in zip(recs, info["marker_flags"]):
            if info["exact_18"]:
                reason = (
                    f"Exact 18-column duplicate inside group {group_id}; "
                    "awaiting written client approval before setting aside extra copies."
                )
            elif has_marker:
                reason = (
                    f"Repeated TXN_NO with marker ({marker_info}) in group {group_id}; "
                    "do not assume test row or QTY=1 is invalid without client confirmation."
                )
            else:
                reason = (
                    f"Repeated TXN_NO in group {group_id} paired with differing row(s); "
                    "awaiting written client confirmation."
                )
            decision_rows.append(
                {
                    "TXN_NO": txn_no,
                    "SOURCE_FILE": rec["SOURCE_FILE"],
                    "SOURCE_LINE": rec["SOURCE_LINE"],
                    "DUPLICATE_GROUP_ID": group_id,
                    "REVIEW_CATEGORY": info["review_category"],
                    "DECISION": "PENDING_CLIENT_DECISION",
                    "REASON": reason,
                    "CLIENT_CONFIRMATION_REQUIRED": "YES",
                    "FINAL_STATUS": "pending_client_decision",
                }
            )

    investigation_path = out_dir / "duplicate_investigation_report.csv"
    decision_log_path = out_dir / "duplicate_decision_log.csv"
    write_csv(investigation_path, INVESTIGATION_FIELDS, group_rows)
    write_csv(decision_log_path, DECISION_LOG_FIELDS, decision_rows)

    summary = {
        "total_source_rows": len(records),
        "repeated_txn_groups": len(group_rows),
        "rows_in_repeated_groups": len(decision_rows),
        "cross_file_groups": cross_file_groups,
        "confirmed_duplicate_groups": 0,
        "unresolved_duplicate_groups": len(group_rows),
        "category_counts": dict(sorted(category_counts.items())),
        "investigation_report": str(investigation_path),
        "decision_log": str(decision_log_path),
    }

    print("========== DUPLICATE INVESTIGATION (18-COL, PII-SAFE) ==========")
    print(f"Total source rows scanned: {summary['total_source_rows']}")
    print(f"Repeated TXN_NO groups: {summary['repeated_txn_groups']}")
    print(f"Rows in repeated groups: {summary['rows_in_repeated_groups']}")
    print(f"Cross-file groups: {summary['cross_file_groups']}")
    print("Category breakdown:")
    for cat, cnt in summary["category_counts"].items():
        print(f"  {cat}: {cnt}")
    print(f"Saved: {investigation_path}")
    print(f"Saved: {decision_log_path}")
    return summary


if __name__ == "__main__":
    run_duplicate_investigation()
