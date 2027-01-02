"""LEGACY preliminary manual duplicate inspection (7-field filter only).

NOTE: This script filters only on 7 columns (TXN_DATE, TYPE, VARIETY, GRADE,
QTY, RATE, AMOUNT) and misses groups that differ only in PARTY_NAME.
Use scripts/investigate_duplicates.py as the authoritative 18-column,
PII-safe duplicate investigation.
"""

from pathlib import Path
import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(":memory:")

csv_pattern = str(RAW_DIR / "*.csv").replace("'", "''")

con.execute(f"""
    CREATE VIEW raw_client AS
    SELECT *
    FROM read_csv(
        '{csv_pattern}',
        all_varchar = true,
        union_by_name = true,
        filename = true
    )
""")

manual_rows = con.execute("""
    WITH manual_groups AS (
        SELECT TXN_NO
        FROM raw_client
        WHERE TXN_NO IS NOT NULL
        GROUP BY TXN_NO
        HAVING COUNT(*) > 1
        AND (
            COUNT(DISTINCT TXN_DATE) > 1
            OR COUNT(DISTINCT TYPE) > 1
            OR COUNT(DISTINCT VARIETY) > 1
            OR COUNT(DISTINCT GRADE) > 1
            OR COUNT(DISTINCT QTY) > 1
            OR COUNT(DISTINCT RATE) > 1
            OR COUNT(DISTINCT AMOUNT) > 1
        )
    )
    SELECT
        r.TXN_NO,
        r.TXN_DATE,
        r.TYPE,
        r.VARIETY,
        r.GRADE,
        r.QTY,
        r.UNIT,
        r.RATE,
        r.AMOUNT,
        r.MARKET,
        r.filename
    FROM raw_client r
    INNER JOIN manual_groups m
        ON r.TXN_NO = m.TXN_NO
    ORDER BY r.TXN_NO, r.TXN_DATE
""").fetchdf()

output_file = OUTPUT_DIR / "manual_duplicate_rows.csv"
manual_rows.to_csv(output_file, index=False)

print("========== MANUAL DUPLICATE REVIEW ==========")
print("Transaction groups:", manual_rows["TXN_NO"].nunique())
print("Total rows:", len(manual_rows))
print("Saved at:", output_file)
print("\nFirst 20 rows:")
print(manual_rows.head(20).to_string(index=False))

con.close()
