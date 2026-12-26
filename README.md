# HarvestIQ

## Agricultural Data Foundation and Market Analytics

HarvestIQ is a data analytics platform developed for Tunga Valley Areca Growers' Cooperative Society Ltd.

The project analyses historical arecanut procurement and tender transactions and compares cooperative prices with public APMC market data.

## Technology Stack

- Python 3.11+
- DuckDB
- Parquet
- Polars / pandas
- Pandera
- Streamlit
- Pytest
- Docker
- GitHub Actions

## Phase 1 Objectives

- Process twelve months of agricultural transaction data.
- Validate and reconcile all transaction records.
- Integrate public Agmarknet market prices and arrivals.
- Build analytical warehouse tables.
- Calculate business performance metrics.
- Develop an interactive Streamlit dashboard.
- Produce data quality reports and business findings.

## Project Setup

### 1. Create a virtual environment

```powershell
python -m venv .venv
```

### 2. Activate the environment (Windows PowerShell)

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run Tests

```powershell
python -m pytest
```

## Data Protection

- Original client transaction files must remain unchanged.
- Raw client data must not be committed to version control.
- Farmer names and mobile numbers must not appear in dashboard outputs, reports or logs.
- Use member codes for analytical reporting.

## Development and Reproducibility

- Document data processing and business-rule decisions.
- Use automated tests to validate pipeline behaviour.
- Use Docker for environment consistency.
- Use GitHub Actions for automated testing and pipeline checks.

## Project Status

Phase 1 – Data Foundation and Market Analytics.

Release: v1.0.0