"""Phase 5: Apply ONLY client-approved data corrections (PII-safe, non-destructive)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from common import (
    CONFIG_PATH,
    PII_COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
    is_rule_approved,
    load_approved_rules,
    norm_str,
    parse_date_strict,
    parse_number_strict,
    read_all_source_rows,
    write_csv,
)

CORRECTION_LOG_FIELDS = [
    "SOURCE_FILE",
    "SOURCE_LINE",
    "TXN_NO",
    "COLUMN_NAME",
    "ORIGINAL_VALUE",
    "CORRECTED_VALUE",
    "CORRECTION_REASON",
    "APPLIED_RULE",
    "CLIENT_APPROVAL_REF",
]


def apply_approved_corrections_to_row(
    record: dict[str, Any],
    rules_config: dict[str, Any],
) -> tuple[list[dict[str, str]], dict[str, str] | None]:
    """Compute approved corrections and approved set-aside decision for one row.

    Returns (corrections_list, set_aside_dict_or_None).
    Never applies unapproved rules. Never mutates source files or raw dicts.
    """
    raw = record["raw"]
    rules = rules_config.get("rules", {})
    corrections: list[dict[str, str]] = []
    set_aside: dict[str, str] | None = None

    # 1. DATE-01: Standardize valid TXN_DATE and PAY_DATE to ISO YYYY-MM-DD
    if is_rule_approved(rules_config, "DATE-01_standardize_date_format"):
        ref = norm_str(rules["DATE-01_standardize_date_format"].get("client_approval_ref"))
        for col in ("TXN_DATE", "PAY_DATE"):
            original = norm_str(raw.get(col))
            dt, _, state = parse_date_strict(original)
            if state == "valid" and dt is not None:
                iso_val = dt.isoformat()
                if iso_val != original:
                    corrections.append(
                        {
                            "column": col,
                            "original_value": original,
                            "corrected_value": iso_val,
                            "reason": "Standardize valid date string to ISO YYYY-MM-DD",
                            "applied_rule": "DATE-01_standardize_date_format",
                            "approval_ref": ref,
                        }
                    )

    # 2. CAT-01 / CAT-02 / CAT-03: Approved categorical mappings
    for rule_key, col in (
        ("CAT-01_type_standardization", "TYPE"),
        ("CAT-02_variety_standardization", "VARIETY"),
        ("CAT-03_grade_standardization", "GRADE"),
    ):
        if is_rule_approved(rules_config, rule_key):
            rule = rules[rule_key]
            mapping = rule.get("mapping") or {}
            original = norm_str(raw.get(col))
            if original in mapping and norm_str(mapping[original]) != original:
                corrections.append(
                    {
                        "column": col,
                        "original_value": original,
                        "corrected_value": norm_str(mapping[original]),
                        "reason": f"Apply client-approved {col} standardization mapping",
                        "applied_rule": rule_key,
                        "approval_ref": norm_str(rule.get("client_approval_ref")),
                    }
                )

    # 3. UNIT-01: Approved Bag -> Kg conversion factor
    if is_rule_approved(rules_config, "UNIT-01_bag_to_kg_conversion"):
        rule = rules["UNIT-01_bag_to_kg_conversion"]
        factor = rule.get("bag_to_kg_factor")
        if factor and float(factor) > 0 and norm_str(raw.get("UNIT")) == "Bag":
            qty, q_state = parse_number_strict(raw.get("QTY"))
            if q_state == "valid" and qty is not None:
                new_qty_kg = round(qty * float(factor), 4)
                corrections.append(
                    {
                        "column": "QTY_KG_EQUIV",
                        "original_value": f"{qty} Bag",
                        "corrected_value": f"{new_qty_kg} Kg",
                        "reason": f"Convert Bag to Kg using client-approved factor ({factor} kg/Bag)",
                        "applied_rule": "UNIT-01_bag_to_kg_conversion",
                        "approval_ref": norm_str(rule.get("client_approval_ref")),
                    }
                )

    # 4. ADV-01: Approved advance-only set-aside (only if QTY == 0)
    if is_rule_approved(rules_config, "ADV-01_advance_only_policy"):
        rule = rules["ADV-01_advance_only_policy"]
        if norm_str(rule.get("policy")) == "set_aside_qty_zero":
            qty, q_state = parse_number_strict(raw.get("QTY"))
            if q_state == "valid" and qty == 0:
                set_aside = {
                    "rule_id": "ADV-01_advance_only_policy",
                    "reason": "advance only (approved policy)",
                }

    # Redact any PII column just in case a future rule touches one
    for corr in corrections:
        if corr["column"] in PII_COLUMNS:
            corr["original_value"] = "<REDACTED_PII>"
            corr["corrected_value"] = "<REDACTED_PII>"

    return corrections, set_aside


def run_apply_corrections(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Execute all formally approved rules and write the corrections audit log."""
    out_dir = output_dir or PROCESSED_DIR
    records = read_all_source_rows(raw_dir or RAW_DIR)
    rules_config = load_approved_rules(config_path or CONFIG_PATH)

    approved_rules = [
        key for key in sorted(rules_config.get("rules", {})) if is_rule_approved(rules_config, key)
    ]
    log_rows: list[dict[str, Any]] = []
    rows_corrected = 0
    rows_set_aside_by_rule = 0

    for rec in records:
        corrections, set_aside = apply_approved_corrections_to_row(rec, rules_config)
        if corrections:
            rows_corrected += 1
            for corr in corrections:
                log_rows.append(
                    {
                        "SOURCE_FILE": rec["SOURCE_FILE"],
                        "SOURCE_LINE": rec["SOURCE_LINE"],
                        "TXN_NO": rec["TXN_NO"],
                        "COLUMN_NAME": corr["column"],
                        "ORIGINAL_VALUE": corr["original_value"],
                        "CORRECTED_VALUE": corr["corrected_value"],
                        "CORRECTION_REASON": corr["reason"],
                        "APPLIED_RULE": corr["applied_rule"],
                        "CLIENT_APPROVAL_REF": corr["approval_ref"],
                    }
                )
        if set_aside is not None:
            rows_set_aside_by_rule += 1

    log_path = out_dir / "corrections_applied_log.csv"
    write_csv(log_path, CORRECTION_LOG_FIELDS, log_rows)

    summary = {
        "total_source_rows": len(records),
        "approved_rules_active": approved_rules,
        "approved_rules_count": len(approved_rules),
        "rows_with_corrections": rows_corrected,
        "correction_entries_written": len(log_rows),
        "rows_set_aside_by_approved_rules": rows_set_aside_by_rule,
        "corrections_log_path": str(log_path),
    }

    print("========== APPLY APPROVED DATA CORRECTIONS ==========")
    print(f"Active approved rules: {len(approved_rules)} ({approved_rules or 'NONE'})")
    print(f"Rows with approved corrections: {rows_corrected}")
    print(f"Correction log entries: {len(log_rows)}")
    print(f"Saved: {log_path}")
    return summary


if __name__ == "__main__":
    run_apply_corrections()
