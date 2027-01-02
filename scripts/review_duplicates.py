"""LEGACY preliminary duplicate review (7-field comparison only).

NOTE: This script compares only 7 columns (TXN_DATE, TYPE, VARIETY, GRADE,
QTY, RATE, AMOUNT) and misses differences in PARTY_NAME and other fields.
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

report = con.execute("""
    SELECT
        TXN_NO,
        COUNT(*) AS row_count,
        COUNT(DISTINCT TXN_DATE) AS date_variations,
        COUNT(DISTINCT QTY) AS quantity_variations,
        COUNT(DISTINCT RATE) AS rate_variations,
        COUNT(DISTINCT AMOUNT) AS amount_variations,
        COUNT(DISTINCT VARIETY) AS variety_variations,
        COUNT(DISTINCT GRADE) AS grade_variations,
        COUNT(DISTINCT TYPE) AS type_variations,
        CASE
            WHEN COUNT(*) > 1
             AND COUNT(DISTINCT TXN_DATE) = 1
             AND COUNT(DISTINCT TYPE) = 1
             AND COUNT(DISTINCT VARIETY) = 1
             AND COUNT(DISTINCT GRADE) = 1
             AND COUNT(DISTINCT QTY) = 1
             AND COUNT(DISTINCT RATE) = 1
             AND COUNT(DISTINCT AMOUNT) = 1
            THEN 'POTENTIAL_EXACT_DUPLICATE'
            ELSE 'REQUIRES_MANUAL_REVIEW'
        END AS review_status
    FROM raw_client
    WHERE TXN_NO IS NOT NULL
    GROUP BY TXN_NO
    HAVING COUNT(*) > 1
    ORDER BY TXN_NO
""").fetchdf()

output_file = OUTPUT_DIR / "duplicate_comparison_report.csv"
report.to_csv(output_file, index=False)

print("========== COMPARISON REPORT ==========")
print("Repeated transaction groups:", len(report))
print("\nReview status summary:")
print(report["review_status"].value_counts().to_string())
print("\nReport saved at:", output_file)
print("\nSample:")
print(report.head(15).to_string(index=False))

con.close()
