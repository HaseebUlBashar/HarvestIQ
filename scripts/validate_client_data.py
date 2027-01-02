"""Phases 7 & 8: Explicit 18-column validation and quantity/unit validation (PII-safe)."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from common import (
    CONFIG_PATH,
    EXPECTED_MAX_TXN_DATE,
    EXPECTED_MIN_TXN_DATE,
    KNOWN_GRADES,
    KNOWN_REMARKS,
    KNOWN_TYPES,
    KNOWN_UNITS,
    KNOWN_VARIETIES,
    PROCESSED_DIR,
    PURCHASE_TYPES,
    RAW_DIR,
    detect_test_demo_marker,
    evaluate_amount_candidate,
    extract_file_year_month,
    is_rule_approved,
    load_approved_rules,
    norm_str,
    parse_date_strict,
    parse_number_strict,
    read_all_source_rows,
    write_csv,
)

VALIDATION_FIELDS = [
    "COLUMN_NAME",
    "VALIDATION_RULE",
    "ROWS_CHECKED",
    "FAILURES",
    "SEVERITY",
    "STATUS",
    "EXPLANATION",
    "SAMPLE_ANON_REFS",
]

QTY_REPORT_FIELDS = [
    "UNIT",
    "ROW_COUNT",
    "MIN_QTY",
    "MAX_QTY",
    "SUM_RAW_QTY_DO_NOT_COMBINE_ACROSS_UNITS",
    "QTY_EQ_1_COUNT",
    "QTY_LE_0_COUNT",
    "RATE_LT_1000_COUNT",
    "RATE_GE_10000_COUNT",
    "APPROVED_KG_FACTOR",
    "CONVERSION_STATUS",
    "NOTES",
]

MOBILE_RE = re.compile(r"^\d{10}$")
TXN_NO_RE = re.compile(r"^TV\d{5}$")


def _sample_refs(refs: list[str], limit: int = 5) -> str:
    return "; ".join(refs[:limit])


def run_validation(
    raw_dir: Path | None = None,
    output_dir: Path | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Validate all 18 original business columns and produce quantity validation report."""
    out_dir = output_dir or PROCESSED_DIR
    records = read_all_source_rows(raw_dir or RAW_DIR)
    rules_config = load_approved_rules(config_path or CONFIG_PATH)
    total = len(records)

    txn_counts: Counter[str] = Counter(r["TXN_NO"] for r in records if r["TXN_NO"])
    results: list[dict[str, Any]] = []

    def add_check(
        col: str,
        rule: str,
        failed_refs: list[str],
        severity: str,
        explanation: str,
        rows_checked: int = total,
        status_override: str | None = None,
    ) -> None:
        fail_count = len(failed_refs)
        if status_override is not None:
            status = status_override
        elif fail_count == 0:
            status = "PASS"
        elif severity == "INFO":
            status = "INFO"
        else:
            status = "FAIL"
        results.append(
            {
                "COLUMN_NAME": col,
                "VALIDATION_RULE": rule,
                "ROWS_CHECKED": rows_checked,
                "FAILURES": fail_count,
                "SEVERITY": severity,
                "STATUS": status,
                "EXPLANATION": explanation,
                "SAMPLE_ANON_REFS": _sample_refs(failed_refs),
            }
        )

    def ref(rec: dict[str, Any]) -> str:
        return f"{rec['SOURCE_FILE']}:L{rec['SOURCE_LINE']}({rec['TXN_NO'] or 'BLANK'})"

    # 1. TXN_NO
    add_check(
        "TXN_NO",
        "not_missing",
        [ref(r) for r in records if not r["TXN_NO"]],
        "CRITICAL",
        "Every transaction row must have a non-blank TXN_NO.",
    )
    add_check(
        "TXN_NO",
        "format_TV_plus_5_digits",
        [ref(r) for r in records if r["TXN_NO"] and not TXN_NO_RE.match(r["TXN_NO"])],
        "MEDIUM",
        "Expected TXN_NO pattern is TV followed by 5 digits.",
    )
    add_check(
        "TXN_NO",
        "no_repeated_txn_no",
        [ref(r) for r in records if txn_counts[r["TXN_NO"]] > 1],
        "HIGH",
        "Repeated TXN_NO rows require client duplicate decision before deduplication.",
    )

    # 2. TXN_DATE
    txn_missing = []
    txn_invalid = []
    txn_out_of_range = []
    txn_month_mismatch = []
    txn_formats: Counter[str] = Counter()
    for r in records:
        dt, fmt, state = parse_date_strict(r["raw"].get("TXN_DATE"))
        if state == "empty":
            txn_missing.append(ref(r))
        elif state == "invalid":
            txn_invalid.append(ref(r))
        elif dt is not None:
            txn_formats[fmt or "unknown"] += 1
            if dt < EXPECTED_MIN_TXN_DATE or dt > EXPECTED_MAX_TXN_DATE:
                txn_out_of_range.append(ref(r))
            ym = extract_file_year_month(r["SOURCE_FILE"])
            if ym and (dt.year, dt.month) != ym:
                txn_month_mismatch.append(ref(r))
    add_check("TXN_DATE", "not_missing", txn_missing, "CRITICAL", "TXN_DATE must be populated.")
    add_check("TXN_DATE", "valid_calendar_date", txn_invalid, "CRITICAL", "TXN_DATE must parse cleanly.")
    add_check(
        "TXN_DATE",
        "within_dec2025_nov2026",
        txn_out_of_range,
        "MEDIUM",
        "Expected reporting window is 2025-12-01 through 2026-11-30.",
    )
    add_check(
        "TXN_DATE",
        "matches_source_file_month",
        txn_month_mismatch,
        "MEDIUM",
        "TXN_DATE year/month should match its monthly CSV filename.",
    )
    add_check(
        "TXN_DATE",
        "single_standardized_format",
        [f"formats_detected={len(txn_formats)}"],
        "LOW",
        f"Mixed date formats observed: {dict(txn_formats)}. Standardization awaits approval (DATE-01).",
        status_override="PENDING_RULE" if len(txn_formats) > 1 else "PASS",
    )

    # 3. TYPE
    add_check(
        "TYPE",
        "not_missing",
        [ref(r) for r in records if not norm_str(r["raw"].get("TYPE"))],
        "CRITICAL",
        "Transaction TYPE must be populated.",
    )
    add_check(
        "TYPE",
        "in_observed_domain",
        [ref(r) for r in records if norm_str(r["raw"].get("TYPE")) not in KNOWN_TYPES],
        "HIGH",
        f"Unexpected TYPE values outside {sorted(KNOWN_TYPES)}.",
    )
    add_check(
        "TYPE",
        "standardized_casing_and_aliases",
        [],
        "LOW",
        "6 raw TYPE variants exist (Kharidi/Purchase/Member supply; Sale/Tender Sale/SALE). Mapping awaits CAT-01.",
        status_override="PENDING_RULE",
    )

    # 4. PARTY_CODE (PII - never print values)
    add_check(
        "PARTY_CODE",
        "missing_value_review",
        [ref(r) for r in records if not norm_str(r["raw"].get("PARTY_CODE"))],
        "LOW",
        "Blank PARTY_CODE values flagged for client verification (no PII exposed).",
        status_override="INFO",
    )

    # 5. PARTY_NAME (PII - never print values)
    add_check(
        "PARTY_NAME",
        "not_missing",
        [ref(r) for r in records if not norm_str(r["raw"].get("PARTY_NAME"))],
        "HIGH",
        "Every transaction should have a party name (values never exposed in reports).",
    )
    test_demo_refs = [
        f"{ref(r)}[{detect_test_demo_marker(r['raw'])[1]}]"
        for r in records
        if detect_test_demo_marker(r["raw"])[0]
    ]
    add_check(
        "PARTY_NAME",
        "no_test_or_demo_markers",
        test_demo_refs,
        "HIGH",
        "Rows carrying 'test' or 'demo' markers in PARTY_NAME require client review (raw names redacted).",
    )

    # 6. MOBILE (PII - never print values)
    add_check(
        "MOBILE",
        "optional_missing_info",
        [ref(r) for r in records if not norm_str(r["raw"].get("MOBILE"))],
        "INFO",
        "Missing MOBILE is NOT automatically invalid per draft quality rules.",
        status_override="INFO",
    )
    bad_mobile = [
        ref(r)
        for r in records
        if norm_str(r["raw"].get("MOBILE")) and not MOBILE_RE.match(norm_str(r["raw"].get("MOBILE")))
    ]
    add_check(
        "MOBILE",
        "ten_digit_format_when_present",
        bad_mobile,
        "MEDIUM",
        "Non-blank MOBILE values must be exactly 10 digits.",
        rows_checked=sum(1 for r in records if norm_str(r["raw"].get("MOBILE"))),
    )

    # 7. VILLAGE (PII-sensitive - never print values)
    add_check(
        "VILLAGE",
        "optional_missing_info",
        [ref(r) for r in records if not norm_str(r["raw"].get("VILLAGE"))],
        "INFO",
        "Missing VILLAGE observed; confirm whether mandatory for member purchases.",
        status_override="INFO",
    )

    # 8. VARIETY
    add_check(
        "VARIETY",
        "not_missing",
        [ref(r) for r in records if not norm_str(r["raw"].get("VARIETY"))],
        "HIGH",
        "VARIETY must be populated.",
    )
    add_check(
        "VARIETY",
        "in_observed_domain",
        [ref(r) for r in records if norm_str(r["raw"].get("VARIETY")) not in KNOWN_VARIETIES],
        "HIGH",
        f"Unexpected VARIETY values outside {sorted(KNOWN_VARIETIES)}.",
    )
    add_check(
        "VARIETY",
        "standardized_aliases",
        [],
        "LOW",
        "11 raw VARIETY spellings exist (including Rashi Idi). Mapping awaits CAT-02.",
        status_override="PENDING_RULE",
    )

    # 9. GRADE
    add_check(
        "GRADE",
        "not_missing",
        [ref(r) for r in records if not norm_str(r["raw"].get("GRADE"))],
        "HIGH",
        "GRADE must be populated.",
    )
    add_check(
        "GRADE",
        "in_observed_domain",
        [ref(r) for r in records if norm_str(r["raw"].get("GRADE")) not in KNOWN_GRADES],
        "HIGH",
        f"Unexpected GRADE values outside {sorted(KNOWN_GRADES)}.",
    )
    add_check(
        "GRADE",
        "standardized_aliases",
        [],
        "LOW",
        "6 raw GRADE aliases exist (Old/Previous year/Hale; Current/New/Hosa). Mapping awaits CAT-03.",
        status_override="PENDING_RULE",
    )

    # 10. QTY
    qty_bad = []
    qty_neg = []
    qty_zero = []
    for r in records:
        val, state = parse_number_strict(r["raw"].get("QTY"))
        if state != "valid":
            qty_bad.append(ref(r))
        elif val is not None and val < 0:
            qty_neg.append(ref(r))
        elif val == 0:
            qty_zero.append(ref(r))
    add_check("QTY", "numeric_and_present", qty_bad, "CRITICAL", "QTY must be present and numeric.")
    add_check("QTY", "non_negative", qty_neg, "CRITICAL", "Negative quantities are invalid unless approved.")
    add_check("QTY", "non_zero", qty_zero, "HIGH", "Zero-quantity rows checked to identify advance-only entries.")

    # 11. UNIT
    add_check(
        "UNIT",
        "in_known_units",
        [ref(r) for r in records if norm_str(r["raw"].get("UNIT")) not in KNOWN_UNITS],
        "CRITICAL",
        "UNIT must be one of: Bag, Kg, Qtl.",
    )
    bag_refs = [ref(r) for r in records if norm_str(r["raw"].get("UNIT")) == "Bag"]
    add_check(
        "UNIT",
        "bag_conversion_factor_approved",
        bag_refs,
        "MEDIUM",
        "Bag rows cannot be converted to Kg/Qtl until client approves conversion factor (UNIT-01).",
        status_override="PASS"
        if is_rule_approved(rules_config, "UNIT-01_bag_to_kg_conversion")
        else "PENDING_RULE",
    )

    # 12. RATE
    rate_bad = []
    rate_nonpos = []
    rate_lt_1000 = 0
    rate_ge_10000 = 0
    for r in records:
        val, state = parse_number_strict(r["raw"].get("RATE"))
        if state != "valid":
            rate_bad.append(ref(r))
        elif val is not None and val <= 0:
            rate_nonpos.append(ref(r))
        elif val is not None:
            if val < 1000:
                rate_lt_1000 += 1
            elif val >= 10000:
                rate_ge_10000 += 1
    add_check("RATE", "numeric_and_present", rate_bad, "CRITICAL", "RATE must be numeric and present.")
    add_check("RATE", "positive_value", rate_nonpos, "CRITICAL", "RATE must be greater than zero.")
    add_check(
        "RATE",
        "single_rate_basis",
        [],
        "MEDIUM",
        f"Mixed rate bases detected: {rate_lt_1000} rows <1,000 (likely Rs/Kg) and {rate_ge_10000} rows >=10,000 (likely Rs/Qtl). Awaits RATE-01.",
        status_override="PENDING_RULE",
    )

    # 13. AMOUNT
    amt_bad = []
    amt_nonpos = []
    amt_mismatch = []
    for r in records:
        val, state = parse_number_strict(r["raw"].get("AMOUNT"))
        if state != "valid":
            amt_bad.append(ref(r))
        elif val is not None and val <= 0:
            amt_nonpos.append(ref(r))
        ok, _, ratio = evaluate_amount_candidate(r["raw"])
        if not ok:
            amt_mismatch.append(f"{ref(r)}[ratio={ratio}]")
    add_check("AMOUNT", "numeric_and_present", amt_bad, "CRITICAL", "AMOUNT must be numeric and present.")
    add_check("AMOUNT", "positive_value", amt_nonpos, "CRITICAL", "AMOUNT must be greater than zero.")
    add_check(
        "AMOUNT",
        "reconciles_with_qty_and_rate_within_2pct",
        amt_mismatch,
        "HIGH",
        "Deviations >2% from candidate QTY*RATE (provisional 65 kg/Bag & Rs/Kg<1000). Confirm discounts vs entry errors (AMT-01).",
    )

    # 14. MARKET
    add_check(
        "MARKET",
        "missing_market_policy_review",
        [ref(r) for r in records if not norm_str(r["raw"].get("MARKET"))],
        "MEDIUM",
        "Blank MARKET values observed on purchase-side rows; confirm handling (MKT-01).",
    )

    # 15. PAY_DATE
    pay_missing = []
    pay_invalid = []
    pay_before = []
    for r in records:
        pdt, _, pstate = parse_date_strict(r["raw"].get("PAY_DATE"))
        tdt, _, tstate = parse_date_strict(r["raw"].get("TXN_DATE"))
        if pstate == "empty":
            pay_missing.append(ref(r))
        elif pstate == "invalid":
            pay_invalid.append(f"{ref(r)}[{norm_str(r['raw'].get('PAY_DATE'))}]")
        elif pdt is not None and tdt is not None and tstate == "valid" and pdt < tdt:
            pay_before.append(ref(r))
    add_check(
        "PAY_DATE",
        "optional_missing_info",
        pay_missing,
        "INFO",
        "Blank PAY_DATE may represent unpaid/pending settlements; confirm with client.",
        status_override="INFO",
    )
    add_check(
        "PAY_DATE",
        "valid_calendar_date",
        pay_invalid,
        "HIGH",
        "Impossible February 2026 calendar dates found in PAY_DATE (DATE-02).",
    )
    add_check(
        "PAY_DATE",
        "on_or_after_txn_date",
        pay_before,
        "MEDIUM",
        "PAY_DATE earlier than TXN_DATE; confirm advance settlement vs entry error (DATE-03).",
    )

    # 16. REMARKS
    add_check(
        "REMARKS",
        "optional_missing_info",
        [ref(r) for r in records if not norm_str(r["raw"].get("REMARKS"))],
        "INFO",
        "Missing REMARKS is allowed per draft data quality rules.",
        status_override="INFO",
    )
    add_check(
        "REMARKS",
        "in_observed_domain",
        [ref(r) for r in records if norm_str(r["raw"].get("REMARKS")) not in KNOWN_REMARKS],
        "LOW",
        f"Unexpected REMARKS values outside {sorted(KNOWN_REMARKS)}.",
    )
    chali_refs = [ref(r) for r in records if norm_str(r["raw"].get("REMARKS")).lower() == "chali"]
    add_check(
        "REMARKS",
        "chali_mapping_confirmation",
        chali_refs,
        "LOW",
        "'chali' appears in REMARKS (not VARIETY). Confirm REM-01 before remapping.",
        status_override="PENDING_RULE",
    )

    # 17. MEMBER_NO (PII - never print values)
    missing_member_purchase = [
        ref(r)
        for r in records
        if norm_str(r["raw"].get("TYPE")) in PURCHASE_TYPES
        and not norm_str(r["raw"].get("MEMBER_NO"))
    ]
    missing_member_sale = [
        ref(r)
        for r in records
        if norm_str(r["raw"].get("TYPE")) not in PURCHASE_TYPES
        and not norm_str(r["raw"].get("MEMBER_NO"))
    ]
    add_check(
        "MEMBER_NO",
        "missing_on_purchase_side_review",
        missing_member_purchase,
        "MEDIUM",
        "Purchase-side rows lacking MEMBER_NO (including 'Member supply'). Confirm non-member policy (MEM-01).",
    )
    add_check(
        "MEMBER_NO",
        "missing_on_sale_side_info",
        missing_member_sale,
        "INFO",
        "Sale-side rows are expected to omit farmer MEMBER_NO; confirm buyer identifier policy.",
        status_override="INFO",
    )

    # 18. ADVANCE_ADJ
    adv_bad = []
    adv_neg = []
    adv_empty = []
    for r in records:
        val, state = parse_number_strict(r["raw"].get("ADVANCE_ADJ"))
        if state == "empty":
            adv_empty.append(ref(r))
        elif state == "invalid":
            adv_bad.append(ref(r))
        elif val is not None and val < 0:
            adv_neg.append(ref(r))
    add_check(
        "ADVANCE_ADJ",
        "optional_missing_info",
        adv_empty,
        "INFO",
        "Blank ADVANCE_ADJ indicates no recorded advance adjustment.",
        status_override="INFO",
    )
    add_check(
        "ADVANCE_ADJ",
        "numeric_when_present",
        adv_bad,
        "HIGH",
        "Non-blank ADVANCE_ADJ must parse as a number (commas allowed).",
        rows_checked=total - len(adv_empty),
    )
    add_check(
        "ADVANCE_ADJ",
        "non_negative_when_present",
        adv_neg,
        "HIGH",
        "ADVANCE_ADJ should not be negative without approval.",
        rows_checked=total - len(adv_empty),
    )

    # Phase 8: Quantity / Unit validation report
    unit_buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        unit_buckets[norm_str(r["raw"].get("UNIT")) or "<BLANK>"].append(r)

    bag_approved = is_rule_approved(rules_config, "UNIT-01_bag_to_kg_conversion")
    bag_factor = rules_config["rules"]["UNIT-01_bag_to_kg_conversion"].get("bag_to_kg_factor")
    qty_rows: list[dict[str, Any]] = []
    for unit, items in sorted(unit_buckets.items()):
        qtys = [parse_number_strict(r["raw"].get("QTY"))[0] for r in items]
        valid_qtys = [q for q in qtys if q is not None]
        rates = [parse_number_strict(r["raw"].get("RATE"))[0] for r in items]
        valid_rates = [rt for rt in rates if rt is not None]
        if unit == "Kg":
            factor_str = "1"
            conv_status = "NATIVE_KG"
            notes = "Standard metric unit; do not combine directly with Bag or Qtl."
        elif unit == "Qtl":
            factor_str = "100"
            conv_status = "STANDARD_METRIC_1QTL_EQ_100KG"
            notes = "Standard metric quintal (100 kg); preserve original unit in raw audit."
        elif unit == "Bag":
            if bag_approved and bag_factor:
                factor_str = str(bag_factor)
                conv_status = "APPROVED_FACTOR"
                notes = f"Converted using client-approved factor {bag_factor} kg/Bag."
            else:
                factor_str = ""
                conv_status = "UNRESOLVED_AWAITING_CLIENT_APPROVAL"
                notes = (
                    "DO NOT assume fixed kg/Bag. Empirical AMOUNT/(QTY*RATE) suggests ~65 kg/Bag; "
                    "awaiting written client confirmation (UNIT-01)."
                )
        else:
            factor_str = ""
            conv_status = "UNKNOWN_UNIT"
            notes = "Unexpected unit; requires client review."

        qty_rows.append(
            {
                "UNIT": unit,
                "ROW_COUNT": len(items),
                "MIN_QTY": min(valid_qtys) if valid_qtys else "",
                "MAX_QTY": max(valid_qtys) if valid_qtys else "",
                "SUM_RAW_QTY_DO_NOT_COMBINE_ACROSS_UNITS": round(sum(valid_qtys), 4),
                "QTY_EQ_1_COUNT": sum(1 for q in valid_qtys if q == 1.0),
                "QTY_LE_0_COUNT": sum(1 for q in valid_qtys if q <= 0.0),
                "RATE_LT_1000_COUNT": sum(1 for rt in valid_rates if rt < 1000),
                "RATE_GE_10000_COUNT": sum(1 for rt in valid_rates if rt >= 10000),
                "APPROVED_KG_FACTOR": factor_str,
                "CONVERSION_STATUS": conv_status,
                "NOTES": notes,
            }
        )

    col_report_path = out_dir / "column_validation_report.csv"
    qty_report_path = out_dir / "quantity_validation_report.csv"
    summary_path = out_dir / "validation_summary.json"

    write_csv(col_report_path, VALIDATION_FIELDS, results)
    write_csv(qty_report_path, QTY_REPORT_FIELDS, qty_rows)

    status_counts = Counter(r["STATUS"] for r in results)
    columns_validated = sorted({r["COLUMN_NAME"] for r in results})
    summary = {
        "total_source_rows": total,
        "columns_validated_count": len(columns_validated),
        "columns_validated": columns_validated,
        "total_checks": len(results),
        "checks_passed": status_counts.get("PASS", 0),
        "checks_failed": status_counts.get("FAIL", 0),
        "checks_pending_rule": status_counts.get("PENDING_RULE", 0),
        "checks_info": status_counts.get("INFO", 0),
        "total_failure_instances": sum(r["FAILURES"] for r in results if r["STATUS"] == "FAIL"),
        "unit_conversion_ready": bag_approved,
        "pii_exposed": False,
        "outputs": {
            "column_validation_report": str(col_report_path),
            "quantity_validation_report": str(qty_report_path),
            "validation_summary": str(summary_path),
        },
    }
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print("========== COLUMN & QUANTITY VALIDATION ==========")
    print(f"Columns validated: {summary['columns_validated_count']}/18")
    print(
        f"Checks: {summary['total_checks']} total | "
        f"{summary['checks_passed']} PASS | {summary['checks_failed']} FAIL | "
        f"{summary['checks_pending_rule']} PENDING_RULE | {summary['checks_info']} INFO"
    )
    print(f"Saved: {col_report_path}")
    print(f"Saved: {qty_report_path}")
    print(f"Saved: {summary_path}")
    return summary


if __name__ == "__main__":
    run_validation()
