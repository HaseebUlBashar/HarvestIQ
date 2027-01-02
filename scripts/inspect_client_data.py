
from pathlib import Path
import duckdb

# 1. Locate the HarvestIQ project
PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"

# 2. Find all client CSV files
csv_files = list(RAW_DIR.glob("*.csv"))

print("\n========== HARVESTIQ DATA INSPECTION ==========")

if not csv_files:
    raise FileNotFoundError(f"No CSV files found in {RAW_DIR}")

print(f"\nCSV files found: {len(csv_files)}")

if len(csv_files) != 12:
    print("WARNING: Expected 12 CSV files. Please check the raw folder.")

# 3. Connect to DuckDB (in-memory only)
con = duckdb.connect(database=":memory:")

# 4. Load all CSV files into one temporary view.
# Keep columns as text initially because client files
# contain mixed date and numeric formats.
csv_pattern = str(RAW_DIR / "*.csv")

con.execute(f"""
    CREATE VIEW raw_client AS
    SELECT *
    FROM read_csv(
        '{csv_pattern.replace("'", "''")}',
        all_varchar = true,
        union_by_name = true,
        filename = true
    )
""")

# 5. Display total records
total_rows = con.execute(
    "SELECT COUNT(*) FROM raw_client"
).fetchone()[0]

print(f"\nTotal records loaded: {total_rows}")

# 6. Display records per CSV file
print("\n========== FILE-WISE ROW COUNTS ==========")

file_counts = con.execute("""
    SELECT
        filename,
        COUNT(*) AS total_rows
    FROM raw_client
    GROUP BY filename
    ORDER BY filename
""").fetchall()

for filename, count in file_counts:
    print(f"{Path(filename).name}: {count} rows")

# 7. Display column names
columns = [
    row[0]
    for row in con.execute("DESCRIBE raw_client").fetchall()
    if row[0] != "filename"
]

print("\n========== COLUMN NAMES ==========")

for column in columns:
    print(column)

print(f"\nTotal business columns: {len(columns)}")

# 8. Count blank or missing values in each column
print("\n========== MISSING VALUE COUNTS ==========")

for column in columns:
    safe_column = '"' + column.replace('"', '""') + '"'

    query = f"""
        SELECT COUNT(*)
        FROM raw_client
        WHERE {safe_column} IS NULL
           OR TRIM({safe_column}) = ''
    """

    missing = con.execute(query).fetchone()[0]

    print(f"{column}: {missing}")

# 9. Check transaction number duplicates
print("\n========== DUPLICATE TRANSACTION NUMBERS ==========")

duplicates = con.execute("""
    SELECT COUNT(*)
    FROM (
        SELECT TXN_NO
        FROM raw_client
        WHERE TRIM(TXN_NO) <> ''
        GROUP BY TXN_NO
        HAVING COUNT(*) > 1
    )
""").fetchone()[0]

print(f"Repeated TXN_NO values: {duplicates}")

print("\n========== INSPECTION COMPLETED ==========")

con.close()
