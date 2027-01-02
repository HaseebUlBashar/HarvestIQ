"""Phase 11: Automated pytest suite for HarvestIQ Week 2 data quality & audit."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = PROJECT_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from apply_data_corrections import apply_approved_corrections_to_row
from build_clean_dataset import build_clean_dataset
from classify_source_rows import classify_all_rows
from common import (
    BUSINESS_COLUMNS,
    CONFIG_PATH,
    PENDING_STATUS,
    PII_COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
    VALID_AUDIT_STATUSES,
    load_approved_rules,
    norm_str,
    read_all_source_rows,
)
from final_audit import run_final_audit
from investigate_duplicates import run_duplicate_investigation
from validate_client_data import run_validation


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture(scope="session")
def source_records() -> list[dict]:
    return read_all_source_rows(RAW_DIR)


@pytest.fixture(scope="session")
def audit_rows() -> list[dict[str, str]]:
    path = PROCESSED_DIR / "row_status_audit.csv"
    assert path.exists(), "row_status_audit.csv missing; run scripts/run_week2_pipeline.py first"
    return _read_csv_rows(path)


def test_01_all_source_rows_have_unique_audit_identities(source_records, audit_rows):
    source_ids = {(r["SOURCE_FILE"], r["SOURCE_LINE"]) for r in source_records}
    audit_ids = [(r["SOURCE_FILE"], int(r["SOURCE_LINE"])) for r in audit_rows]
    assert len(audit_ids) == len(set(audit_ids)), "Duplicate audit identities detected"
    assert set(audit_ids) == source_ids


def test_02_no_source_records_silently_dropped(source_records, audit_rows):
    assert len(audit_rows) == len(source_records)
    cleaned = _read_csv_rows(PROCESSED_DIR / "cleaned_transactions.csv")
    pending = _read_csv_rows(PROCESSED_DIR / "pending_review_rows.csv")
    set_aside = _read_csv_rows(PROCESSED_DIR / "set_aside_rows.csv")
    assert len(cleaned) + len(pending) + len(set_aside) == len(source_records)


def test_03_every_status_is_valid(audit_rows):
    invalid = [r for r in audit_rows if r["STATUS"] not in VALID_AUDIT_STATUSES]
    assert not invalid, f"Found invalid statuses: {invalid[:5]}"


def test_04_corrections_preserve_original_values(audit_rows):
    for row in audit_rows:
        if row["STATUS"] == "loaded_with_stated_correction":
            assert row["CORRECTION_APPLIED"] == "YES"
            assert row["ORIGINAL_VALUE"].strip() != ""
            assert row["CORRECTED_VALUE"].strip() != ""
            assert row["DECISION_REFERENCE"].strip() != ""

    # Verify approved-rule engine records original & corrected values in isolation
    sample_record = {
        "SOURCE_FILE": "sample.csv",
        "SOURCE_LINE": 2,
        "TXN_NO": "TV00001",
        "raw": {col: "" for col in BUSINESS_COLUMNS} | {"TXN_DATE": "31-01-2026"},
    }
    approved_cfg = {
        "rules": {
            "DATE-01_standardize_date_format": {
                "approved": True,
                "client_approval_ref": "CLIENT-REF-TEST-001",
            }
        }
    }
    corrections, _ = apply_approved_corrections_to_row(sample_record, approved_cfg)
    assert len(corrections) == 1
    assert corrections[0]["original_value"] == "31-01-2026"
    assert corrections[0]["corrected_value"] == "2026-01-31"


def test_05_set_aside_records_have_written_reasons(audit_rows):
    for row in audit_rows:
        if row["STATUS"] == "set_aside":
            assert row["SET_ASIDE_REASON"].strip() != ""
            assert row["DECISION_REFERENCE"].strip() != ""


def test_06_unresolved_decisions_are_identified(audit_rows):
    rules_cfg = load_approved_rules(CONFIG_PATH)
    unapproved = [
        k
        for k, v in rules_cfg["rules"].items()
        if not (v.get("approved") is True and norm_str(v.get("client_approval_ref")))
    ]
    assert len(unapproved) > 0, "Expected unapproved client rules to be tracked explicitly"
    pending = [r for r in audit_rows if r["STATUS"] == PENDING_STATUS]
    assert len(pending) > 0
    assert all(r["REVIEW_REQUIRED"] == "YES" for r in pending)
    assert all(r["DECISION_REFERENCE"].strip() != "" for r in pending)


def test_07_unit_conversion_requires_approved_factor():
    qty_rows = _read_csv_rows(PROCESSED_DIR / "quantity_validation_report.csv")
    by_unit = {r["UNIT"]: r for r in qty_rows}
    assert set(by_unit.keys()) == {"Bag", "Kg", "Qtl"}

    rules_cfg = load_approved_rules(CONFIG_PATH)
    bag_rule = rules_cfg["rules"]["UNIT-01_bag_to_kg_conversion"]
    if not (bag_rule.get("approved") is True and norm_str(bag_rule.get("client_approval_ref"))):
        assert by_unit["Bag"]["APPROVED_KG_FACTOR"] == ""
        assert by_unit["Bag"]["CONVERSION_STATUS"] == "UNRESOLVED_AWAITING_CLIENT_APPROVAL"

    # Unapproved factor must NOT alter a Bag row
    sample_bag = {
        "SOURCE_FILE": "sample.csv",
        "SOURCE_LINE": 2,
        "TXN_NO": "TV00002",
        "raw": {col: "" for col in BUSINESS_COLUMNS} | {"UNIT": "Bag", "QTY": "10"},
    }
    unapproved_cfg = {
        "rules": {
            "UNIT-01_bag_to_kg_conversion": {
                "approved": False,
                "client_approval_ref": "",
                "bag_to_kg_factor": 65,
            }
        }
    }
    corrections, _ = apply_approved_corrections_to_row(sample_bag, unapproved_cfg)
    assert corrections == []


def test_08_validation_reports_generated_for_all_18_columns():
    col_report_path = PROCESSED_DIR / "column_validation_report.csv"
    qty_report_path = PROCESSED_DIR / "quantity_validation_report.csv"
    summary_path = PROCESSED_DIR / "validation_summary.json"
    assert col_report_path.exists()
    assert qty_report_path.exists()
    assert summary_path.exists()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["columns_validated_count"] == 18
    assert set(summary["columns_validated"]) == set(BUSINESS_COLUMNS)
    assert summary["total_checks"] == len(_read_csv_rows(col_report_path))


def test_09_personal_information_not_exposed_in_new_outputs(source_records):
    raw_names = {
        norm_str(r["raw"].get("PARTY_NAME"))
        for r in source_records
        if len(norm_str(r["raw"].get("PARTY_NAME"))) >= 6
    }
    raw_mobiles = {
        norm_str(r["raw"].get("MOBILE"))
        for r in source_records
        if len(norm_str(r["raw"].get("MOBILE"))) >= 8
    }

    pii_safe_outputs = [
        PROCESSED_DIR / "duplicate_investigation_report.csv",
        PROCESSED_DIR / "duplicate_decision_log.csv",
        PROCESSED_DIR / "row_status_audit.csv",
        PROCESSED_DIR / "corrections_applied_log.csv",
        PROCESSED_DIR / "cleaned_transactions.csv",
        PROCESSED_DIR / "pending_review_rows.csv",
        PROCESSED_DIR / "set_aside_rows.csv",
        PROCESSED_DIR / "column_validation_report.csv",
        PROCESSED_DIR / "quantity_validation_report.csv",
        PROCESSED_DIR / "validation_summary.json",
        PROCESSED_DIR / "final_audit_report.json",
        PROCESSED_DIR / "final_audit_report.csv",
    ]
    for path in pii_safe_outputs:
        assert path.exists(), f"Expected PII-safe output missing: {path}"
        if path.suffix == ".csv":
            with path.open("r", encoding="utf-8", newline="") as handle:
                header = set(csv.DictReader(handle).fieldnames or [])
            assert not (header & PII_COLUMNS), f"Raw PII column exposed in {path.name}: {header & PII_COLUMNS}"
        content = path.read_text(encoding="utf-8")
        # Spot check all raw mobile numbers and party names do not appear
        for mob in raw_mobiles:
            assert mob not in content, f"Raw MOBILE exposed in {path.name}"
        # Check names longer than 8 chars to avoid generic dictionary substring collisions
        for name in raw_names:
            if len(name) >= 8 and name.lower() not in {"customer", "merchant", "supplier"}:
                assert name not in content, f"Raw PARTY_NAME exposed in {path.name}"


def test_10_final_row_reconciliation_report_consistent():
    json_path = PROCESSED_DIR / "final_audit_report.json"
    csv_path = PROCESSED_DIR / "final_audit_report.csv"
    assert json_path.exists()
    assert csv_path.exists()
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["source_to_audit_reconciled"] is True
    assert report["audit_to_outputs_reconciled"] is True
    assert (
        report["loaded_rows"]
        + report["loaded_with_stated_correction_rows"]
        + report["set_aside_rows"]
        + report["pending_client_decision_rows"]
        == report["actual_source_rows"]
    )
    if report["pending_client_decision_rows"] > 0:
        assert report["all_rows_finally_classified"] is False
        assert report["overall_status"] == "PARTIAL_PENDING_CLIENT_DECISIONS"


def test_11_duplicate_records_remain_traceable():
    inv = _read_csv_rows(PROCESSED_DIR / "duplicate_investigation_report.csv")
    dec = _read_csv_rows(PROCESSED_DIR / "duplicate_decision_log.csv")
    assert len(inv) == 73
    assert len(dec) == 148
    required_dec_cols = {
        "TXN_NO",
        "SOURCE_FILE",
        "SOURCE_LINE",
        "DUPLICATE_GROUP_ID",
        "REVIEW_CATEGORY",
        "DECISION",
        "REASON",
        "CLIENT_CONFIRMATION_REQUIRED",
        "FINAL_STATUS",
    }
    assert required_dec_cols.issubset(set(dec[0].keys()))
    assert sum(int(r["GROUP_SIZE"]) for r in inv) == len(dec)


def test_12_rerun_does_not_duplicate_audit_rows(tmp_path):
    # Run twice into an isolated temp output dir and confirm identical row counts & hashes
    out_dir = tmp_path / "processed"
    run_duplicate_investigation(raw_dir=RAW_DIR, output_dir=out_dir)
    first = classify_all_rows(raw_dir=RAW_DIR, output_dir=out_dir, config_path=CONFIG_PATH)
    build_clean_dataset(raw_dir=RAW_DIR, output_dir=out_dir, config_path=CONFIG_PATH)
    run_validation(raw_dir=RAW_DIR, output_dir=out_dir, config_path=CONFIG_PATH)
    audit_1 = run_final_audit(raw_dir=RAW_DIR, output_dir=out_dir)

    second = classify_all_rows(raw_dir=RAW_DIR, output_dir=out_dir, config_path=CONFIG_PATH)
    build_clean_dataset(raw_dir=RAW_DIR, output_dir=out_dir, config_path=CONFIG_PATH)
    audit_2 = run_final_audit(raw_dir=RAW_DIR, output_dir=out_dir)

    assert first["total_audit_rows"] == second["total_audit_rows"] == first["total_source_rows"]
    assert first["unique_audit_identities"] == second["unique_audit_identities"]
    assert audit_1["actual_source_rows"] == audit_2["actual_source_rows"]
    assert audit_2["duplicate_audit_identities"] == 0
    assert audit_2["source_to_audit_reconciled"] is True
    assert audit_2["audit_to_outputs_reconciled"] is True


def test_13_all_rows_finally_classified_gate():
    """Explicit readiness gate: expected to SKIP until client approves pending rules."""
    report = json.loads((PROCESSED_DIR / "final_audit_report.json").read_text(encoding="utf-8"))
    if report["pending_client_decision_rows"] > 0:
        pytest.skip(
            f"{report['pending_client_decision_rows']} rows remain pending_client_decision "
            "awaiting written client rule approval (not falsely marked final)."
        )
    assert report["all_rows_finally_classified"] is True
