"""Phase 12: Automated HarvestIQ Week 2 data quality pipeline orchestrator."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from apply_data_corrections import run_apply_corrections
from build_clean_dataset import build_clean_dataset
from classify_source_rows import classify_all_rows
from common import CONFIG_PATH, PROJECT_DIR, load_approved_rules
from final_audit import run_final_audit
from investigate_duplicates import run_duplicate_investigation
from validate_client_data import run_validation

SCRIPTS_DIR = PROJECT_DIR / "scripts"


def _run_legacy_script(script_name: str, capture_pii_safe: bool = True) -> None:
    """Run an existing read-only script safely without failing on harmless output."""
    script_path = SCRIPTS_DIR / script_name
    if not script_path.exists():
        raise FileNotFoundError(f"Required script missing: {script_path}")
    proc = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(PROJECT_DIR),
        capture_output=capture_pii_safe,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Stage script {script_name} failed with exit code {proc.returncode}"
        )
    print(f"  [OK] {script_name} completed (stdout suppressed for PII safety).")


def run_pipeline() -> dict:
    """Execute all 11 Week 2 stages in deterministic, safe, idempotent order."""
    print("============================================================")
    print("HARVESTIQ WEEK 2 DATA QUALITY & AUDIT PIPELINE")
    print("============================================================")

    print("\n[Stage 1/11] Source inspection (existing script)")
    _run_legacy_script("inspect_client_data.py")

    print("\n[Stage 2/11] Data profiling (existing script)")
    _run_legacy_script("profile_client_data.py")

    print("\n[Stage 3/11] Duplicate investigation (18-column, PII-safe)")
    dup_summary = run_duplicate_investigation()

    print("\n[Stage 4/11] Duplicate source tracing (existing script)")
    _run_legacy_script("trace_duplicate_source.py")

    print("\n[Stage 5/11] Business rules loading")
    rules_cfg = load_approved_rules(CONFIG_PATH)
    total_rules = len(rules_cfg.get("rules", {}))
    approved_count = sum(
        1
        for r in rules_cfg.get("rules", {}).values()
        if r.get("approved") is True and (r.get("client_approval_ref") or "").strip()
    )
    print(f"  Loaded {total_rules} rule definitions ({approved_count} approved, {total_rules - approved_count} pending).")

    print("\n[Stage 6/11] Row-level classification audit")
    cls_summary = classify_all_rows()

    print("\n[Stage 7/11] Approved data corrections")
    corr_summary = run_apply_corrections()

    print("\n[Stage 8/11] Clean / pending / set-aside dataset build")
    clean_summary = build_clean_dataset()

    print("\n[Stage 9-10/11] Column validation (18 cols) & quantity/unit validation")
    val_summary = run_validation()

    print("\n[Stage 11/11] Final reconciliation audit")
    audit_summary = run_final_audit()

    print("\n============================================================")
    print(f"PIPELINE FINISHED — Status: {audit_summary['overall_status']}")
    print("============================================================")

    if not audit_summary["source_to_audit_reconciled"]:
        raise RuntimeError("CRITICAL: Source-to-audit reconciliation failed!")
    if not audit_summary["audit_to_outputs_reconciled"]:
        raise RuntimeError("CRITICAL: Audit-to-output reconciliation failed!")

    return {
        "duplicate_summary": dup_summary,
        "classification_summary": cls_summary,
        "corrections_summary": corr_summary,
        "clean_dataset_summary": clean_summary,
        "validation_summary": val_summary,
        "final_audit": audit_summary,
    }


if __name__ == "__main__":
    run_pipeline()
