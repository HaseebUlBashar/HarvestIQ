"""Shared PII-safe utilities for HarvestIQ Week 2 data quality automation."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
CONFIG_PATH = PROJECT_DIR / "config" / "approved_rules.json"

BUSINESS_COLUMNS: tuple[str, ...] = (
    "TXN_NO",
    "TXN_DATE",
    "TYPE",
    "PARTY_CODE",
    "PARTY_NAME",
    "MOBILE",
    "VILLAGE",
    "VARIETY",
    "GRADE",
    "QTY",
    "UNIT",
    "RATE",
    "AMOUNT",
    "MARKET",
    "PAY_DATE",
    "REMARKS",
    "MEMBER_NO",
    "ADVANCE_ADJ",
)

# Columns considered personally identifiable / farmer-confidential.
PII_COLUMNS: frozenset[str] = frozenset(
    {"PARTY_CODE", "PARTY_NAME", "MOBILE", "VILLAGE", "MEMBER_NO"}
)

NON_PII_COLUMNS: tuple[str, ...] = tuple(
    col for col in BUSINESS_COLUMNS if col not in PII_COLUMNS
)

DATE_FORMATS: tuple[str, ...] = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%y", "%d-%b-%y")

VALID_FINAL_STATUSES: frozenset[str] = frozenset(
    {"loaded", "loaded_with_stated_correction", "set_aside"}
)
PENDING_STATUS: str = "pending_client_decision"
VALID_AUDIT_STATUSES: frozenset[str] = VALID_FINAL_STATUSES | {PENDING_STATUS}

TEST_MARKER_RE = re.compile(r"\b(test|sample|dummy|demo)\b", re.IGNORECASE)
EXPECTED_MIN_TXN_DATE = date(2025, 12, 1)
EXPECTED_MAX_TXN_DATE = date(2026, 11, 30)

PURCHASE_TYPES: frozenset[str] = frozenset({"Kharidi", "Purchase", "Member supply"})
SALE_TYPES: frozenset[str] = frozenset({"Sale", "Tender Sale", "SALE"})
KNOWN_TYPES: frozenset[str] = PURCHASE_TYPES | SALE_TYPES

KNOWN_VARIETIES: frozenset[str] = frozenset(
    {
        "Saraku",
        "Sarak",
        "Bette",
        "Betta",
        "Gorabalu",
        "Gora",
        "Gorbalu",
        "Rashi",
        "Rasi",
        "RASHI",
        "Rashi Idi",
    }
)
KNOWN_GRADES: frozenset[str] = frozenset(
    {"Old", "Previous year", "Hale", "Current", "New", "Hosa"}
)
KNOWN_UNITS: frozenset[str] = frozenset({"Qtl", "Bag", "Kg"})
KNOWN_REMARKS: frozenset[str] = frozenset(
    {"", "fungus", "chali", "advance adj", "moisture"}
)


def norm_str(value: Any) -> str:
    """Trim whitespace and convert None to empty string."""
    if value is None:
        return ""
    return str(value).strip()


def anonymize_identifier(prefix: str, value: Any) -> str:
    """Return a deterministic coded identifier without exposing raw PII."""
    cleaned = norm_str(value)
    if not cleaned:
        return ""
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:10].upper()
    return f"{prefix}_{digest}"


def compute_row_hash(row: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 hash over all 18 raw trimmed column values."""
    payload = {col: norm_str(row.get(col, "")) for col in BUSINESS_COLUMNS}
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_date_strict(value: Any) -> tuple[date | None, str | None, str]:
    """Parse a date strictly against known source formats.

    Returns (parsed_date_or_None, matched_format_or_None, state) where state is
    one of: 'empty', 'valid', 'invalid'.
    """
    cleaned = norm_str(value)
    if not cleaned:
        return None, None, "empty"
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date(), fmt, "valid"
        except ValueError:
            continue
    return None, None, "invalid"


def parse_number_strict(value: Any) -> tuple[float | None, str]:
    """Parse a numeric string (allowing thousands commas).

    Returns (float_or_None, state) where state is 'empty', 'valid', or 'invalid'.
    """
    cleaned = norm_str(value).replace(",", "")
    if not cleaned:
        return None, "empty"
    try:
        return float(cleaned), "valid"
    except ValueError:
        return None, "invalid"


def detect_test_demo_marker(row: dict[str, Any]) -> tuple[bool, str]:
    """Check whether PARTY_NAME/REMARKS/TXN_NO/VILLAGE carry a test/demo marker.

    Returns (has_marker, redacted_description) without exposing raw PII.
    """
    for col in ("PARTY_NAME", "REMARKS", "TXN_NO", "VILLAGE"):
        match = TEST_MARKER_RE.search(norm_str(row.get(col, "")))
        if match:
            return True, f"{col}:{match.group(1).lower()}"
    return False, ""


def extract_file_year_month(filename: str) -> tuple[int, int] | None:
    """Extract (YYYY, MM) from TVAG_areca_YYYY_MM.csv filenames."""
    match = re.search(r"(\d{4})_(\d{2})", filename)
    if not match:
        return None
    return int(match.group(1)), int(match.group(2))


def redact_row_for_export(row: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a source row with PII columns replaced by coded IDs."""
    return {
        "TXN_NO": norm_str(row.get("TXN_NO")),
        "TXN_DATE": norm_str(row.get("TXN_DATE")),
        "TYPE": norm_str(row.get("TYPE")),
        "PARTY_REF_ID": anonymize_identifier("PTY", row.get("PARTY_CODE") or row.get("PARTY_NAME")),
        "MEMBER_FLAG": "MEMBER" if norm_str(row.get("MEMBER_NO")) else "BLANK_MEMBER_NO",
        "MEMBER_REF_ID": anonymize_identifier("MEM", row.get("MEMBER_NO")),
        "HAS_MOBILE": "YES" if norm_str(row.get("MOBILE")) else "NO",
        "VILLAGE_REF_ID": anonymize_identifier("VLG", row.get("VILLAGE")),
        "VARIETY": norm_str(row.get("VARIETY")),
        "GRADE": norm_str(row.get("GRADE")),
        "QTY": norm_str(row.get("QTY")),
        "UNIT": norm_str(row.get("UNIT")),
        "RATE": norm_str(row.get("RATE")),
        "AMOUNT": norm_str(row.get("AMOUNT")),
        "MARKET": norm_str(row.get("MARKET")),
        "PAY_DATE": norm_str(row.get("PAY_DATE")),
        "REMARKS": norm_str(row.get("REMARKS")),
        "ADVANCE_ADJ": norm_str(row.get("ADVANCE_ADJ")),
    }


def read_all_source_rows(raw_dir: Path | None = None) -> list[dict[str, Any]]:
    """Read all raw CSV files deterministically without altering them.

    Each returned item has keys:
    - SOURCE_FILE
    - SOURCE_LINE (1-indexed CSV line; header is 1, first data row is 2)
    - TXN_NO
    - ORIGINAL_ROW_HASH
    - raw (dict of all raw columns)
    """
    target_dir = raw_dir or RAW_DIR
    csv_files = sorted(target_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {target_dir}")

    records: list[dict[str, Any]] = []
    for file_path in csv_files:
        with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for line_no, raw_row in enumerate(reader, start=2):
                records.append(
                    {
                        "SOURCE_FILE": file_path.name,
                        "SOURCE_LINE": line_no,
                        "TXN_NO": norm_str(raw_row.get("TXN_NO")),
                        "ORIGINAL_ROW_HASH": compute_row_hash(raw_row),
                        "raw": raw_row,
                    }
                )
    return records


def load_approved_rules(config_path: Path | None = None) -> dict[str, Any]:
    """Load the approved business rules configuration JSON."""
    target = config_path or CONFIG_PATH
    if not target.exists():
        raise FileNotFoundError(f"Approved rules config not found: {target}")
    with target.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data


def is_rule_approved(rules_config: dict[str, Any], rule_key: str) -> bool:
    """Return True only when a rule has approved=True and a non-empty approval ref."""
    rule = rules_config.get("rules", {}).get(rule_key, {})
    return bool(rule.get("approved") is True and norm_str(rule.get("client_approval_ref")))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    """Write a CSV file deterministically using UTF-8."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def evaluate_amount_candidate(row: dict[str, Any]) -> tuple[bool, float | None, float | None]:
    """Check AMOUNT consistency under empirical (UNCONFIRMED) unit/rate assumptions.

    Assumption tested strictly for anomaly flagging (NOT for modifying data):
    - RATE < 1000 interpreted as Rs/Kg; RATE >= 10000 interpreted as Rs/Qtl
    - Bag provisionally tested at 65 kg ONLY to detect extreme (>2%) deviations

    Returns (is_consistent_within_2pct, expected_amount_candidate, ratio_actual_to_expected).
    """
    qty, q_state = parse_number_strict(row.get("QTY"))
    rate, r_state = parse_number_strict(row.get("RATE"))
    amt, a_state = parse_number_strict(row.get("AMOUNT"))
    unit = norm_str(row.get("UNIT"))

    if q_state != "valid" or r_state != "valid" or a_state != "valid":
        return False, None, None
    assert qty is not None and rate is not None and amt is not None
    if qty <= 0 or rate <= 0:
        return False, None, None

    if rate < 1000:
        rate_per_qtl = rate * 100.0
    else:
        rate_per_qtl = rate

    if unit == "Qtl":
        expected = qty * rate_per_qtl
    elif unit == "Kg":
        expected = qty * (rate_per_qtl / 100.0)
    elif unit == "Bag":
        expected = qty * 0.65 * rate_per_qtl
    else:
        return False, None, None

    if expected <= 0:
        return False, None, None

    ratio = amt / expected
    is_ok = abs(amt - expected) / expected <= 0.02
    return is_ok, round(expected, 2), round(ratio, 4)


def find_row_issues(
    record: dict[str, Any],
    txn_counts: dict[str, int],
    rules_config: dict[str, Any],
) -> list[dict[str, str]]:
    """Evaluate all data-quality and unresolved-policy flags for a single source row.

    Returns a list of dicts with keys: rule_id, severity, blocking, note.
    Never exposes raw PII values inside notes.
    """
    raw = record["raw"]
    issues: list[dict[str, str]] = []

    txn_no = record["TXN_NO"]
    if not txn_no:
        issues.append(
            {
                "rule_id": "TXN-01_missing_txn_no",
                "severity": "critical",
                "blocking": "yes",
                "note": "Blank TXN_NO",
            }
        )
    elif txn_counts.get(txn_no, 0) > 1:
        has_marker, marker_info = detect_test_demo_marker(raw)
        if has_marker:
            if not is_rule_approved(rules_config, "DUP-02_test_demo_tagged_duplicates"):
                issues.append(
                    {
                        "rule_id": "DUP-02_test_demo_tagged_duplicates",
                        "severity": "high",
                        "blocking": "yes",
                        "note": f"Repeated TXN_NO with marker ({marker_info}); awaiting client decision",
                    }
                )
        else:
            if not is_rule_approved(rules_config, "DUP-01_exact_duplicates"):
                issues.append(
                    {
                        "rule_id": "DUP-01_repeated_txn_no",
                        "severity": "high",
                        "blocking": "yes",
                        "note": "Repeated TXN_NO group; awaiting client duplicate policy",
                    }
                )

    has_marker, marker_info = detect_test_demo_marker(raw)
    if has_marker and txn_counts.get(txn_no, 0) <= 1:
        issues.append(
            {
                "rule_id": "TEST-01_standalone_marker",
                "severity": "high",
                "blocking": "yes",
                "note": f"Standalone test/demo marker ({marker_info}); awaiting client review",
            }
        )

    txn_dt, _, txn_state = parse_date_strict(raw.get("TXN_DATE"))
    if txn_state != "valid":
        issues.append(
            {
                "rule_id": "DATE-00_invalid_txn_date",
                "severity": "critical",
                "blocking": "yes",
                "note": f"TXN_DATE state={txn_state}",
            }
        )

    pay_dt, _, pay_state = parse_date_strict(raw.get("PAY_DATE"))
    if pay_state == "invalid":
        if not is_rule_approved(rules_config, "DATE-02_invalid_pay_date"):
            issues.append(
                {
                    "rule_id": "DATE-02_invalid_pay_date",
                    "severity": "high",
                    "blocking": "yes",
                    "note": f"Invalid calendar PAY_DATE ({norm_str(raw.get('PAY_DATE'))})",
                }
            )
    elif pay_state == "valid" and txn_dt is not None and pay_dt is not None and pay_dt < txn_dt:
        if not is_rule_approved(rules_config, "DATE-03_pay_date_before_txn_date"):
            issues.append(
                {
                    "rule_id": "DATE-03_pay_date_before_txn_date",
                    "severity": "medium",
                    "blocking": "yes",
                    "note": "PAY_DATE precedes TXN_DATE; confirm advance payment vs data-entry error",
                }
            )

    qty, q_state = parse_number_strict(raw.get("QTY"))
    if q_state != "valid" or (qty is not None and qty <= 0):
        issues.append(
            {
                "rule_id": "QTY-01_invalid_qty",
                "severity": "critical",
                "blocking": "yes",
                "note": f"Invalid/non-positive QTY (state={q_state})",
            }
        )

    rate, r_state = parse_number_strict(raw.get("RATE"))
    if r_state != "valid" or (rate is not None and rate <= 0):
        issues.append(
            {
                "rule_id": "RATE-00_invalid_rate",
                "severity": "critical",
                "blocking": "yes",
                "note": f"Invalid/non-positive RATE (state={r_state})",
            }
        )

    amt, a_state = parse_number_strict(raw.get("AMOUNT"))
    if a_state != "valid" or (amt is not None and amt <= 0):
        issues.append(
            {
                "rule_id": "AMT-00_invalid_amount",
                "severity": "critical",
                "blocking": "yes",
                "note": f"Invalid/non-positive AMOUNT (state={a_state})",
            }
        )

    amt_ok, _, ratio = evaluate_amount_candidate(raw)
    if not amt_ok and not is_rule_approved(rules_config, "AMT-01_amount_reconciliation"):
        issues.append(
            {
                "rule_id": "AMT-01_amount_reconciliation",
                "severity": "high",
                "blocking": "yes",
                "note": f"AMOUNT deviates >2% from candidate qty*rate (ratio={ratio})",
            }
        )

    if norm_str(raw.get("UNIT")) == "Bag" and not is_rule_approved(
        rules_config, "UNIT-01_bag_to_kg_conversion"
    ):
        issues.append(
            {
                "rule_id": "UNIT-01_bag_to_kg_conversion",
                "severity": "medium",
                "blocking": "yes",
                "note": "UNIT is Bag; conversion factor to Kg/Qtl awaits written client approval",
            }
        )

    if not norm_str(raw.get("MARKET")) and not is_rule_approved(
        rules_config, "MKT-01_missing_market_policy"
    ):
        issues.append(
            {
                "rule_id": "MKT-01_missing_market_policy",
                "severity": "medium",
                "blocking": "yes",
                "note": "MARKET is blank; confirm whether expected or requires backfill/exclusion",
            }
        )

    txn_type = norm_str(raw.get("TYPE"))
    if (
        txn_type in PURCHASE_TYPES
        and not norm_str(raw.get("MEMBER_NO"))
        and not is_rule_approved(rules_config, "MEM-01_non_member_supply_policy")
    ):
        issues.append(
            {
                "rule_id": "MEM-01_non_member_supply_policy",
                "severity": "medium",
                "blocking": "yes",
                "note": "Purchase-side row has blank MEMBER_NO; confirm non-member policy",
            }
        )

    if norm_str(raw.get("REMARKS")).lower() == "chali" and not is_rule_approved(
        rules_config, "REM-01_chali_handling"
    ):
        issues.append(
            {
                "rule_id": "REM-01_chali_handling",
                "severity": "low",
                "blocking": "no",
                "note": "REMARKS='chali'; confirm whether chali maps to Rashi variety or is a remark only",
            }
        )

    if norm_str(raw.get("REMARKS")).lower() == "advance adj" and not is_rule_approved(
        rules_config, "ADV-01_advance_only_policy"
    ):
        issues.append(
            {
                "rule_id": "ADV-01_advance_only_policy",
                "severity": "low",
                "blocking": "no",
                "note": "REMARKS='advance adj' with QTY>0; confirm whether distinct from advance-only",
            }
        )

    return issues
