
from pathlib import Path
import csv
from collections import Counter

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

all_rows = []
transaction_counts = Counter()

# Read all original CSV files
for file_path in sorted(RAW_DIR.glob("*.csv")):
    with file_path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for line_number, row in enumerate(reader, start=2):
            txn_no = (row.get("TXN_NO") or "").strip()

            if txn_no:
                transaction_counts[txn_no] += 1

                # Exclude personal and location information
                safe_row = {
                    key: value
                    for key, value in row.items()
                    if key not in {
                        "PARTY_NAME",
                        "MOBILE",
                        "PARTY_CODE",
                        "MEMBER_NO",
                        "VILLAGE",
                    }
                }

                safe_row["SOURCE_FILE"] = file_path.name
                safe_row["SOURCE_LINE"] = line_number
                all_rows.append(safe_row)

# Keep rows belonging to repeated transaction numbers
duplicate_rows = [
    row for row in all_rows
    if transaction_counts[row["TXN_NO"]] > 1
]

output_file = OUTPUT_DIR / "duplicate_source_trace.csv"

if duplicate_rows:
    fieldnames = list(duplicate_rows[0].keys())

    with output_file.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(duplicate_rows)

print("========== SOURCE TRACE ==========")
print("Repeated transaction groups:",
      sum(1 for count in transaction_counts.values() if count > 1))
print("Rows traced:", len(duplicate_rows))
print("Report saved:", output_file)

for row in duplicate_rows:
    if row["TXN_NO"] in {
        "TV10313", "TV10335", "TV11578", "TV12538"
    }:
        print(
            row["TXN_NO"],
            "| File:", row["SOURCE_FILE"],
            "| Line:", row["SOURCE_LINE"],
            "| Qty:", row.get("QTY"),
            "| Unit:", row.get("UNIT"),
            "| Amount:", row.get("AMOUNT")
        )
