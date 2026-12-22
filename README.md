
# HarvestIQ

## Agricultural Data Foundation and Market Analytics

HarvestIQ is a data analytics platform developed for
Tunga Valley Areca Growers' Cooperative Society Ltd.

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

- Process twelve months of agricultural transactions.
- Validate and reconcile transaction records.
- Integrate real Agmarknet market prices and arrivals.
- Build analytical warehouse tables.
- Calculate business performance metrics.
- Develop an interactive Streamlit dashboard.

### Setup

Create a virtual environment:

```bash
python -m venv .venv
```

Activate on Windows Git Bash:

```bash
source .venv/Scripts/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Run Tests

```bash
pytest
```
