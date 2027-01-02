# HarvestIQ

## Agricultural Data Foundation and Market Analytics

HarvestIQ is a data analytics platform developed for **Tunga Valley Areca Growers' Cooperative Society Ltd.**

### Technology Stack

- Python 3.11+
- DuckDB
- Parquet
- Polars
- Pandas
- Pandera
- Streamlit
- Pytest

### Phase 1 Objectives

- Process twelve months of agricultural transactions (December 2025 – November 2026).
- Validate and reconcile transaction records.
- Integrate real Agmarknet market prices and arrivals.
- Build analytical warehouse tables.
- Calculate business performance metrics.
- Develop an interactive Streamlit dashboard.

### Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On Windows Git Bash:

```bash
source .venv/Scripts/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Verify the environment:

```bash
python check_environment.py
```

---

### Week 2 Data Quality, Row Classification & Audit Automation

#### Run the Full Automated Pipeline

```powershell
.\.venv\Scripts\python.exe scripts\run_week2_pipeline.py
```

This runs all 11 stages safely, idempotently, and without modifying `data/raw/` or exposing personal information:
1. `scripts/inspect_client_data.py` — existing source inspection (stdout suppressed for PII safety)
2. `scripts/profile_client_data.py` — existing data profiling (stdout suppressed for PII safety)
3. `scripts/investigate_duplicates.py` — full 18-column duplicate investigation (`duplicate_investigation_report.csv`, `duplicate_decision_log.csv`)
4. `scripts/trace_duplicate_source.py` — existing source-line tracer
5. Load approved business rules from `config/approved_rules.json`
6. `scripts/classify_source_rows.py` — row-level audit (`row_status_audit.csv`)
7. `scripts/apply_data_corrections.py` — executes **only** rules with written client approval (`corrections_applied_log.csv`)
8. `scripts/build_clean_dataset.py` — PII-safe exports (`cleaned_transactions.csv`, `pending_review_rows.csv`, `set_aside_rows.csv`, `clean_dataset_summary.json`)
9. `scripts/validate_client_data.py` — explicit 18-column validation (`column_validation_report.csv`, `validation_summary.json`)
10. `scripts/validate_client_data.py` — quantity & unit validation (`quantity_validation_report.csv`)
11. `scripts/final_audit.py` — source-to-audit-to-output reconciliation (`final_audit_report.json`, `final_audit_report.csv`)

#### Run Individual Scripts

```powershell
.\.venv\Scripts\python.exe scripts\investigate_duplicates.py
.\.venv\Scripts\python.exe scripts\classify_source_rows.py
.\.venv\Scripts\python.exe scripts\apply_data_corrections.py
.\.venv\Scripts\python.exe scripts\build_clean_dataset.py
.\.venv\Scripts\python.exe scripts\validate_client_data.py
.\.venv\Scripts\python.exe scripts\final_audit.py
```

#### Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Key Documentation

- [Data Quality Rules](data_quality_rules.md)
- [Data Quality Decision Log](data_quality_decision_log.md)
- [Project Inspection Report](docs/project_inspection.md)
- [Duplicate Investigation Report](docs/duplicate_investigation.md)
- [Validation Documentation](docs/validation_documentation.md)
- [Final Audit Summary](docs/final_audit_summary.md)
- [Client Clarification Questions](docs/client_clarification_questions.md)

### Privacy & Git Safety

- `data/`, `data/raw/`, `data/processed/`, `data/clean/`, `*.csv`, `*.parquet`, `*.duckdb`, `*.db`, and `.env.*` are excluded via `.gitignore`.
- Never commit raw client CSV files or confidential processed outputs.
- All new Week 2 analytical outputs redact `PARTY_NAME`, `MOBILE`, `PARTY_CODE`, `MEMBER_NO`, and `VILLAGE` using coded identifiers (`PTY_*`, `MEM_*`, `VLG_*`).
- Unapproved business rules remain disabled (`"approved": false`) in `config/approved_rules.json`.

### Known Limitations

- 2,108 of 3,578 source rows currently remain in `pending_client_decision` awaiting written client confirmation on duplicates, test/demo rows, Bag-to-Kg conversion, missing `MARKET`, missing purchase-side `MEMBER_NO`, `AMOUNT` mismatches, and invalid/backdated `PAY_DATE` entries.
- `test_13_all_rows_finally_classified_gate` intentionally skips until those client approvals are recorded.
