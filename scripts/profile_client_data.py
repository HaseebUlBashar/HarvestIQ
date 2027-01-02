
from pathlib import Path
import duckdb

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"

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

print("\n========== HARVESTIQ DATA QUALITY REPORT ==========")

# 1. Transaction types
print("\n1. TRANSACTION TYPES")
print("TYPE | COUNT")

for row in con.execute("""
    SELECT TYPE, COUNT(*)
    FROM raw_client
    GROUP BY TYPE
    ORDER BY TYPE
""").fetchall():
    print(row)

# 2. Quantity units
print("\n2. QUANTITY UNITS")

for row in con.execute("""
    SELECT UNIT, COUNT(*)
    FROM raw_client
    GROUP BY UNIT
    ORDER BY UNIT
""").fetchall():
    print(row)

# 3. Commodity varieties
print("\n3. COMMODITY VARIETIES")

for row in con.execute("""
    SELECT VARIETY, COUNT(*)
    FROM raw_client
    GROUP BY VARIETY
    ORDER BY VARIETY
""").fetchall():
    print(row)

# 4. Grades
print("\n4. GRADES")

for row in con.execute("""
    SELECT GRADE, COUNT(*)
    FROM raw_client
    GROUP BY GRADE
    ORDER BY GRADE
""").fetchall():
    print(row)

# 5. Markets
print("\n5. MARKETS")

for row in con.execute("""
    SELECT MARKET, COUNT(*)
    FROM raw_client
    GROUP BY MARKET
    ORDER BY MARKET
""").fetchall():
    print(row)

# 6. Repeated transaction numbers
print("\n6. REPEATED TRANSACTION NUMBERS")

duplicates = con.execute("""
    SELECT TXN_NO, COUNT(*) AS occurrences
    FROM raw_client
    GROUP BY TXN_NO
    HAVING COUNT(*) > 1
    ORDER BY occurrences DESC
""").fetchall()

print("Repeated transaction number groups:", len(duplicates))

for row in duplicates[:10]:
    print(row)

# 7. Possible advance-only records
print("\n7. ADVANCE-RELATED REMARKS")

for row in con.execute("""
    SELECT REMARKS, COUNT(*)
    FROM raw_client
    WHERE LOWER(REMARKS) LIKE '%advance%'
    GROUP BY REMARKS
    ORDER BY COUNT(*) DESC
""").fetchall():
    print(row)

# 8. Negative quantity and rate checks
print("\n8. NEGATIVE VALUES")

negative_qty = con.execute("""
    SELECT COUNT(*)
    FROM raw_client
    WHERE TRY_CAST(QTY AS DOUBLE) < 0
""").fetchone()[0]

negative_rate = con.execute("""
    SELECT COUNT(*)
    FROM raw_client
    WHERE TRY_CAST(RATE AS DOUBLE) < 0
""").fetchone()[0]

print("Negative quantities:", negative_qty)
print("Negative rates:", negative_rate)

# 9. Completion
print("\n========== QUALITY REPORT COMPLETED ==========")

con.close()
