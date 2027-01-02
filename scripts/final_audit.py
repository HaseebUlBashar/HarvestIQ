"""Phase 10: Final source-to-audit-to-output reconciliation report (PII-safe)."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from common import PENDING_STATUS, PROCESSED_DIR, RAW_DIR, read_all_source_rows, write_csv

REPORT_CSV_FIELDS = ["METRIC", "VALUE", "STATUS", "NOTES"]


def _count_csv_rows(path: Path) -> int:
    if not path.exists():
        return -1
    with path.open("r", encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def run_final_audit(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
) -> dict[str, Any]:
    """Reconcile raw source rows against row audit, duplicate logs, and clean exports."""
    target_raw = raw_dir or RAW_DIR
    out_dir = output_dir or PROCESSED_DIR

    source_files = sorted(target_raw.glob("*.csv"))
    records = read_all_source_rows(target_raw)
    source_ids = {(r["SOURCE_FILE"], r["SOURCE_LINE"]) for r in records}

    audit_path = out_dir / "row_status_audit.csv"
    dup_inv_path = out_dir / "duplicate_investigation_report.csv"
    dup_dec_path = out_dir / "duplicate_decision_log.csv"
    val_sum_path = out_dir / "validation_summary.json"
    cleaned_path = out_dir / "cleaned_transactions.csv"
    pending_path = out_dir / "pending_review_rows.csv"
    set_aside_path = out_dir / "set_aside_rows.csv"

    audit_ids: set[tuple[str, int]] = set()
    dup_audit_ids = 0
    status_counts: Counter[str] = Counter()
    set_aside_missing_reason = 0
    correction_missing_orig = 0

    if not audit_path.exists():
        raise FileNotFoundError(f"Missing audit file: {audit_path}")

    with audit_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            ident = (row["SOURCE_FILE"], int(row["SOURCE_LINE"]))
            if ident in audit_ids:
                dup_audit_ids += 1
            audit_ids.add(ident)
            st = row["STATUS"]
            status_counts[st] += 1
            if st == "set_aside" and not (row.get("SET_ASIDE_REASON") or "").strip():
                set_aside_missing_reason += 1
            if st == "loaded_with_stated_correction" and not (
                row.get("ORIGINAL_VALUE") or ""
            ).strip():
                correction_missing_orig += 1

    missing_from_audit = len(source_ids - audit_ids)
    extra_in_audit = len(audit_ids - source_ids)

    dup_groups_total = 0
    dup_confirmed = 0
    dup_unresolved = 0
    if dup_inv_path.exists():
        with dup_inv_path.open("r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                dup_groups_total += 1
                if row.get("CLIENT_CONFIRMATION_REQUIRED") == "YES":
                    dup_unresolved += 1
                else:
                    dup_confirmed += 1

    dup_decision_rows = _count_csv_rows(dup_dec_path)
    cleaned_rows = _count_csv_rows(cleaned_path)
    pending_rows = _count_csv_rows(pending_path)
    set_aside_rows_file = _count_csv_rows(set_aside_path)

    val_summary: dict[str, Any] = {}
    if val_sum_path.exists():
        val_summary = json.loads(val_sum_path.read_text(encoding="utf-8"))

    loaded_count = status_counts.get("loaded", 0)
    corrected_count = status_counts.get("loaded_with_stated_correction", 0)
    set_aside_count = status_counts.get("set_aside", 0)
    pending_count = status_counts.get(PENDING_STATUS, 0)

    source_to_audit_ok = (
        missing_from_audit == 0
        and extra_in_audit == 0
        and dup_audit_ids == 0
        and len(records) == sum(status_counts.values())
    )
    audit_to_outputs_ok = (
        cleaned_rows == loaded_count + corrected_count
        and pending_rows == pending_count
        and set_aside_rows_file == set_aside_count
    )
    all_finally_classified = pending_count == 0

    report: dict[str, Any] = {
        "source_files_count": len(source_files),
        "actual_source_rows": len(records),
        "unique_source_identities": len(source_ids),
        "unique_audit_identities": len(audit_ids),
        "duplicate_audit_identities": dup_audit_ids,
        "missing_from_audit": missing_from_audit,
        "extra_in_audit": extra_in_audit,
        "loaded_rows": loaded_count,
        "loaded_with_stated_correction_rows": corrected_count,
        "set_aside_rows": set_aside_count,
        "pending_client_decision_rows": pending_count,
        "set_aside_missing_reason": set_aside_missing_reason,
        "correction_missing_original_value": correction_missing_orig,
        "cleaned_transactions_rows": cleaned_rows,
        "pending_review_file_rows": pending_rows,
        "set_aside_file_rows": set_aside_rows_file,
        "repeated_txn_groups": dup_groups_total,
        "confirmed_duplicate_groups": dup_confirmed,
        "unresolved_duplicate_groups": dup_unresolved,
        "duplicate_decision_log_rows": dup_decision_rows,
        "validation_columns_checked": val_summary.get("columns_validated_count", 0),
        "validation_checks_passed": val_summary.get("checks_passed", 0),
        "validation_checks_failed": val_summary.get("checks_failed", 0),
        "validation_checks_pending_rule": val_summary.get("checks_pending_rule", 0),
        "validation_failure_instances": val_summary.get("total_failure_instances", 0),
        "source_to_audit_reconciled": source_to_audit_ok,
        "audit_to_outputs_reconciled": audit_to_outputs_ok,
        "all_rows_finally_classified": all_finally_classified,
        "overall_status": (
            "COMPLETE"
            if (source_to_audit_ok and audit_to_outputs_ok and all_finally_classified)
            else "PARTIAL_PENDING_CLIENT_DECISIONS"
        ),
    }

    csv_rows = [
        {
            "METRIC": "source_files_count",
            "VALUE": report["source_files_count"],
            "STATUS": "PASS" if report["source_files_count"] == 12 else "WARN",
            "NOTES": "Expected 12 monthly CSV files (Dec 2025 - Nov 2026).",
        },
        {
            "METRIC": "actual_source_rows",
            "VALUE": report["actual_source_rows"],
            "STATUS": "INFO",
            "NOTES": "Recalculated directly from data/raw/*.csv.",
        },
        {
            "METRIC": "unique_audit_identities",
            "VALUE": report["unique_audit_identities"],
            "STATUS": "PASS" if source_to_audit_ok else "FAIL",
            "NOTES": f"Missing={missing_from_audit}, Extra={extra_in_audit}, Duplicates={dup_audit_ids}",
        },
        {
            "METRIC": "loaded_rows",
            "VALUE": loaded_count,
            "STATUS": "INFO",
            "NOTES": "Rows with zero blocking unresolved decisions.",
        },
        {
            "METRIC": "loaded_with_stated_correction_rows",
            "VALUE": corrected_count,
            "STATUS": "INFO",
            "NOTES": "Rows transformed only by client-approved rules.",
        },
        {
            "METRIC": "set_aside_rows",
            "VALUE": set_aside_count,
            "STATUS": "PASS" if set_aside_missing_reason == 0 else "FAIL",
            "NOTES": "Every set-aside row requires a written reason.",
        },
        {
            "METRIC": "pending_client_decision_rows",
            "VALUE": pending_count,
            "STATUS": "PENDING" if pending_count > 0 else "PASS",
            "NOTES": "Held separately; NOT falsely marked final.",
        },
        {
            "METRIC": "repeated_txn_groups",
            "VALUE": dup_groups_total,
            "STATUS": "PENDING" if dup_unresolved > 0 else "PASS",
            "NOTES": f"Confirmed={dup_confirmed}, Unresolved={dup_unresolved}, Decision log rows={dup_decision_rows}",
        },
        {
            "METRIC": "validation_checks_failed",
            "VALUE": report["validation_checks_failed"],
            "STATUS": "WARN" if report["validation_checks_failed"] > 0 else "PASS",
            "NOTES": f"Columns={report['validation_columns_checked']}/18, Pass={report['validation_checks_passed']}, PendingRule={report['validation_checks_pending_rule']}",
        },
        {
            "METRIC": "source_to_audit_reconciled",
            "VALUE": source_to_audit_ok,
            "STATUS": "PASS" if source_to_audit_ok else "FAIL",
            "NOTES": "Every source row accounted for exactly once.",
        },
        {
            "METRIC": "audit_to_outputs_reconciled",
            "VALUE": audit_to_outputs_ok,
            "STATUS": "PASS" if audit_to_outputs_ok else "FAIL",
            "NOTES": f"cleaned={cleaned_rows}, pending={pending_rows}, set_aside={set_aside_rows_file}",
        },
        {
            "METRIC": "overall_status",
            "VALUE": report["overall_status"],
            "STATUS": "PASS" if all_finally_classified else "PENDING",
            "NOTES": "Final completion requires all pending client decisions to be approved.",
        },
    ]

    json_path = out_dir / "final_audit_report.json"
    csv_path = out_dir / "final_audit_report.csv"
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_csv(csv_path, REPORT_CSV_FIELDS, csv_rows)

    print("========== FINAL AUDIT & RECONCILIATION ==========")
    print(f"Source files: {report['source_files_count']} | Source rows: {report['actual_source_rows']}")
    print(f"Loaded: {loaded_count} | Corrected: {corrected_count} | Set aside: {set_aside_count} | Pending: {pending_count}")
    print(f"Source-to-audit reconciled: {source_to_audit_ok}")
    print(f"Audit-to-outputs reconciled: {audit_to_outputs_ok}")
    print(f"Overall status: {report['overall_status']}")
    print(f"Saved: {json_path}")
    print(f"Saved: {csv_path}")
    return report


if __name__ == "__main__":
    run_final_audit()
