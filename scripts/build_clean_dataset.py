"""Phase 6: Build PII-safe cleaned dataset, pending review set, and set-aside set."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

from apply_data_corrections import apply_approved_corrections_to_row
from common import (
    CONFIG_PATH,
    PENDING_STATUS,
    PROCESSED_DIR,
    RAW_DIR,
    load_approved_rules,
    parse_date_strict,
    parse_number_strict,
    read_all_source_rows,
    redact_row_for_export,
    write_csv,
)

EXPORT_FIELDS = [
    "SOURCE_FILE",
    "SOURCE_LINE",
    "ORIGINAL_ROW_HASH",
    "AUDIT_STATUS",
    "CORRECTION_APPLIED",
    "DECISION_REFERENCE",
    "SET_ASIDE_REASON",
    "TXN_NO",
    "TXN_DATE",
    "TXN_DATE_ISO_PARSED",
    "TYPE",
    "PARTY_REF_ID",
    "MEMBER_FLAG",
    "MEMBER_REF_ID",
    "HAS_MOBILE",
    "VILLAGE_REF_ID",
    "VARIETY",
    "GRADE",
    "QTY",
    "UNIT",
    "RATE",
    "AMOUNT",
    "MARKET",
    "PAY_DATE",
    "PAY_DATE_ISO_PARSED",
    "REMARKS",
    "ADVANCE_ADJ",
]


def _load_audit_index(audit_path: Path) -> dict[tuple[str, int], dict[str, str]]:
    if not audit_path.exists():
        raise FileNotFoundError(
            f"Audit file missing: {audit_path}. Run classify_source_rows.py first."
        )
    index: dict[tuple[str, int], dict[str, str]] = {}
    with audit_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row["SOURCE_FILE"], int(row["SOURCE_LINE"]))
            if key in index:
                raise ValueError(f"Duplicate key in audit file: {key}")
            index[key] = row
    return index


def build_clean_dataset(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Partition source rows into cleaned, pending, and set-aside PII-safe CSVs."""
    out_dir = output_dir or PROCESSED_DIR
    audit_path = out_dir / "row_status_audit.csv"
    audit_index = _load_audit_index(audit_path)
    records = read_all_source_rows(raw_dir or RAW_DIR)
    rules_config = load_approved_rules(config_path or CONFIG_PATH)

    cleaned_rows: list[dict[str, Any]] = []
    pending_rows: list[dict[str, Any]] = []
    set_aside_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()

    for rec in records:
        key = (rec["SOURCE_FILE"], rec["SOURCE_LINE"])
        if key not in audit_index:
            raise ValueError(f"Source row missing from audit: {key}")
        audit = audit_index[key]
        status = audit["STATUS"]
        status_counts[status] += 1

        export_row = redact_row_for_export(rec["raw"])
        txn_dt, _, txn_state = parse_date_strict(rec["raw"].get("TXN_DATE"))
        pay_dt, _, pay_state = parse_date_strict(rec["raw"].get("PAY_DATE"))

        # Apply ONLY approved corrections to the exported copy (never raw source)
        corrections, _ = apply_approved_corrections_to_row(rec, rules_config)
        for corr in corrections:
            if corr["column"] in export_row:
                export_row[corr["column"]] = corr["corrected_value"]

        # Normalize numeric formatting? NO — preserve raw strings faithfully in QTY/RATE/AMOUNT.
        qty_val, _ = parse_number_strict(rec["raw"].get("QTY"))
        _ = qty_val  # kept read-only; no unapproved rounding/conversion

        export_row.update(
            {
                "SOURCE_FILE": rec["SOURCE_FILE"],
                "SOURCE_LINE": rec["SOURCE_LINE"],
                "ORIGINAL_ROW_HASH": rec["ORIGINAL_ROW_HASH"],
                "AUDIT_STATUS": status,
                "CORRECTION_APPLIED": audit["CORRECTION_APPLIED"],
                "DECISION_REFERENCE": audit["DECISION_REFERENCE"],
                "SET_ASIDE_REASON": audit["SET_ASIDE_REASON"],
                "TXN_DATE_ISO_PARSED": txn_dt.isoformat() if txn_state == "valid" and txn_dt else "",
                "PAY_DATE_ISO_PARSED": pay_dt.isoformat() if pay_state == "valid" and pay_dt else "",
            }
        )

        if status in ("loaded", "loaded_with_stated_correction"):
            cleaned_rows.append(export_row)
        elif status == "set_aside":
            set_aside_rows.append(export_row)
        elif status == PENDING_STATUS:
            pending_rows.append(export_row)
        else:
            raise ValueError(f"Unexpected audit status '{status}' for {key}")

    cleaned_path = out_dir / "cleaned_transactions.csv"
    pending_path = out_dir / "pending_review_rows.csv"
    set_aside_path = out_dir / "set_aside_rows.csv"
    summary_path = out_dir / "clean_dataset_summary.json"

    write_csv(cleaned_path, EXPORT_FIELDS, cleaned_rows)
    write_csv(pending_path, EXPORT_FIELDS, pending_rows)
    write_csv(set_aside_path, EXPORT_FIELDS, set_aside_rows)

    summary = {
        "total_source_rows": len(records),
        "cleaned_transactions_rows": len(cleaned_rows),
        "pending_review_rows": len(pending_rows),
        "set_aside_rows": len(set_aside_rows),
        "partition_sum": len(cleaned_rows) + len(pending_rows) + len(set_aside_rows),
        "reconciles_with_source": (
            len(cleaned_rows) + len(pending_rows) + len(set_aside_rows) == len(records)
        ),
        "status_breakdown": dict(sorted(status_counts.items())),
        "pii_redacted": True,
        "outputs": {
            "cleaned_transactions": str(cleaned_path),
            "pending_review_rows": str(pending_path),
            "set_aside_rows": str(set_aside_path),
        },
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("========== BUILD CLEAN DATASET (PII-SAFE) ==========")
    print(f"Total source rows: {summary['total_source_rows']}")
    print(f"  cleaned_transactions.csv: {summary['cleaned_transactions_rows']} rows")
    print(f"  pending_review_rows.csv:  {summary['pending_review_rows']} rows")
    print(f"  set_aside_rows.csv:       {summary['set_aside_rows']} rows")
    print(f"Partition reconciles: {summary['reconciles_with_source']}")
    print(f"Saved: {summary_path}")
    return summary


if __name__ == "__main__":
    build_clean_dataset()
