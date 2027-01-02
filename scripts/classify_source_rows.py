"""Phase 4: Row-level classification and audit generation (idempotent, PII-safe)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from apply_data_corrections import apply_approved_corrections_to_row
from common import (
    CONFIG_PATH,
    PENDING_STATUS,
    PROCESSED_DIR,
    RAW_DIR,
    VALID_AUDIT_STATUSES,
    find_row_issues,
    load_approved_rules,
    read_all_source_rows,
    write_csv,
)

AUDIT_FIELDS = [
    "SOURCE_FILE",
    "SOURCE_LINE",
    "TXN_NO",
    "ORIGINAL_ROW_HASH",
    "STATUS",
    "CORRECTION_APPLIED",
    "ORIGINAL_VALUE",
    "CORRECTED_VALUE",
    "SET_ASIDE_REASON",
    "DECISION_REFERENCE",
    "REVIEW_REQUIRED",
]


def classify_all_rows(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Classify every source row into a single audit status without dropping rows."""
    out_dir = output_dir or PROCESSED_DIR
    records = read_all_source_rows(raw_dir or RAW_DIR)
    rules_config = load_approved_rules(config_path or CONFIG_PATH)

    txn_counts: dict[str, int] = Counter(r["TXN_NO"] for r in records if r["TXN_NO"])
    seen_identities: set[tuple[str, int]] = set()

    audit_rows: list[dict[str, Any]] = []
    status_counts: Counter[str] = Counter()
    blocking_rule_counts: Counter[str] = Counter()
    informational_rule_counts: Counter[str] = Counter()

    for rec in records:
        identity = (rec["SOURCE_FILE"], rec["SOURCE_LINE"])
        if identity in seen_identities:
            raise ValueError(f"Duplicate audit identity detected: {identity}")
        seen_identities.add(identity)

        issues = find_row_issues(rec, txn_counts, rules_config)
        blocking_issues = [i for i in issues if i["blocking"] == "yes"]
        info_issues = [i for i in issues if i["blocking"] != "yes"]

        for issue in blocking_issues:
            blocking_rule_counts[issue["rule_id"]] += 1
        for issue in info_issues:
            informational_rule_counts[issue["rule_id"]] += 1

        corrections, set_aside_info = apply_approved_corrections_to_row(rec, rules_config)

        if blocking_issues:
            status = PENDING_STATUS
            correction_applied = "NO"
            orig_val = ""
            corr_val = ""
            set_aside_reason = ""
            decision_ref = ";".join(
                sorted({i["rule_id"] for i in blocking_issues + info_issues})
            )
            review_required = "YES"
        elif set_aside_info is not None:
            status = "set_aside"
            correction_applied = "NO"
            orig_val = ""
            corr_val = ""
            set_aside_reason = set_aside_info["reason"]
            if not set_aside_reason.strip():
                raise ValueError(
                    f"Set-aside row missing written reason: {identity}"
                )
            decision_ref = set_aside_info["rule_id"]
            review_required = "NO"
        elif corrections:
            status = "loaded_with_stated_correction"
            correction_applied = "YES"
            orig_val = "; ".join(
                f"{c['column']}={c['original_value']}" for c in corrections
            )
            corr_val = "; ".join(
                f"{c['column']}={c['corrected_value']}" for c in corrections
            )
            set_aside_reason = ""
            decision_ref = ";".join(
                sorted(
                    {c["applied_rule"] for c in corrections}
                    | {i["rule_id"] for i in info_issues}
                )
            )
            review_required = "NO"
        else:
            status = "loaded"
            correction_applied = "NO"
            orig_val = ""
            corr_val = ""
            set_aside_reason = ""
            decision_ref = ";".join(sorted({i["rule_id"] for i in info_issues}))
            review_required = "NO"

        if status not in VALID_AUDIT_STATUSES:
            raise ValueError(f"Invalid audit status '{status}' for {identity}")

        status_counts[status] += 1
        audit_rows.append(
            {
                "SOURCE_FILE": rec["SOURCE_FILE"],
                "SOURCE_LINE": rec["SOURCE_LINE"],
                "TXN_NO": rec["TXN_NO"],
                "ORIGINAL_ROW_HASH": rec["ORIGINAL_ROW_HASH"],
                "STATUS": status,
                "CORRECTION_APPLIED": correction_applied,
                "ORIGINAL_VALUE": orig_val,
                "CORRECTED_VALUE": corr_val,
                "SET_ASIDE_REASON": set_aside_reason,
                "DECISION_REFERENCE": decision_ref,
                "REVIEW_REQUIRED": review_required,
            }
        )

    audit_path = out_dir / "row_status_audit.csv"
    write_csv(audit_path, AUDIT_FIELDS, audit_rows)

    summary = {
        "total_source_rows": len(records),
        "total_audit_rows": len(audit_rows),
        "unique_audit_identities": len(seen_identities),
        "status_counts": {
            "loaded": status_counts.get("loaded", 0),
            "loaded_with_stated_correction": status_counts.get(
                "loaded_with_stated_correction", 0
            ),
            "set_aside": status_counts.get("set_aside", 0),
            PENDING_STATUS: status_counts.get(PENDING_STATUS, 0),
        },
        "blocking_rule_counts": dict(sorted(blocking_rule_counts.items())),
        "informational_rule_counts": dict(sorted(informational_rule_counts.items())),
        "audit_path": str(audit_path),
    }

    print("========== ROW-LEVEL CLASSIFICATION AUDIT ==========")
    print(f"Total source rows: {summary['total_source_rows']}")
    print(f"Total audit rows written: {summary['total_audit_rows']}")
    print(f"Unique identities: {summary['unique_audit_identities']}")
    for k, v in summary["status_counts"].items():
        print(f"  {k}: {v}")
    print("Top blocking unresolved rule flags (rows may have multiple):")
    for k, v in summary["blocking_rule_counts"].items():
        print(f"  {k}: {v}")
    print("Informational (non-blocking) flags:")
    for k, v in summary["informational_rule_counts"].items():
        print(f"  {k}: {v}")
    print(f"Saved: {audit_path}")
    return summary


if __name__ == "__main__":
    classify_all_rows()
