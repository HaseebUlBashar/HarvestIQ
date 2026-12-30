
from pathlib import Path
import csv
import hashlib
import os

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DB_DIR = PROJECT_ROOT / "data" / "processed"
DB_PATH = DB_DIR / "harvestiq.duckdb"
LOG_PATH = PROJECT_ROOT / "logs" / "load_log.csv"

EXPECTED_COLUMNS = [
    "TXN_NO", "TXN_DATE", "TYPE", "PARTY_CODE",
    "PARTY_NAME", "MOBILE", "VILLAGE", "VARIETY",
    "GRADE", "QTY", "UNIT", "RATE", "AMOUNT",
    "MARKET", "PAY_DATE", "REMARKS", "MEMBER_NO",
    "ADVANCE_ADJ",
]

LOG_COLUMNS = [
    "file_name",
    "original_rows",
    "loaded_rows",
    "set_aside_rows",
    "reconciliation_diff",
    "checksum_before",
    "checksum_after",
    "checksum_match",
    "status",
]

INSERT_SQL = f"""
    INSERT INTO raw_transactions (
        {", ".join(f'"{column}"' for column in EXPECTED_COLUMNS)},
        source_file,
        source_row_number
    )
    VALUES ({", ".join(["?"] * 20)})
"""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest().upper()


def read_csv(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if reader.fieldnames != EXPECTED_COLUMNS:
            raise ValueError(
                f"Unexpected columns in {path.name}"
            )

        for row_number, row in enumerate(reader, start=1):
            if None in row:
                raise ValueError(
                    f"Extra CSV fields detected in {path.name}, "
                    f"source row {row_number}"
                )

            values = [
                row[column] if row[column] != "" else None
                for column in EXPECTED_COLUMNS
            ]

            yield values + [path.name, row_number]


def read_load_log():
    if not LOG_PATH.exists():
        raise FileNotFoundError(
            "Existing load_log.csv is required. "
            "Do not create a new baseline automatically."
        )

    with LOG_PATH.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames or not set(LOG_COLUMNS).issubset(
            reader.fieldnames
        ):
            raise ValueError("Load log has an unexpected structure.")

        rows = list(reader)

    result = {}

    for row in rows:
        name = row["file_name"]

        if name in result:
            raise ValueError(f"Duplicate file in load log: {name}")

        result[name] = row

    return result


def write_load_log(rows):
    temporary_path = LOG_PATH.with_suffix(".tmp")

    with temporary_path.open(
        "w", encoding="utf-8", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=LOG_COLUMNS)
        writer.writeheader()

        for row in rows:
            writer.writerow({
                column: row.get(column, "")
                for column in LOG_COLUMNS
            })

    os.replace(temporary_path, LOG_PATH)


def verify_existing_file(connection, filename, expected_rows):
    result = connection.execute(
        """
        SELECT
            COUNT(*),
            COUNT(DISTINCT source_row_number),
            MIN(source_row_number),
            MAX(source_row_number)
        FROM raw_transactions
        WHERE source_file = ?
        """,
        [filename],
    ).fetchone()

    count, distinct_rows, first_row, last_row = result

    if count == 0:
        return False

    if (
        count != expected_rows
        or distinct_rows != expected_rows
        or first_row != 1
        or last_row != expected_rows
    ):
        raise RuntimeError(
            f"Inconsistent existing database records for {filename}. "
            "No new records were inserted."
        )

    return True


def main():
    DB_DIR.mkdir(parents=True, exist_ok=True)

    files = sorted(RAW_DIR.glob("*.csv"))

    if not files:
        raise FileNotFoundError("No raw CSV files found.")

    log = read_load_log()

    file_names = {path.name for path in files}

    missing_log_entries = file_names - set(log)

    if missing_log_entries:
        raise ValueError(
            "Files missing from load log: "
            + ", ".join(sorted(missing_log_entries))
        )

    connection = duckdb.connect(str(DB_PATH))

    results = []

    try:
        connection.execute("BEGIN TRANSACTION")

        column_definitions = ", ".join(
            f'"{column}" VARCHAR' for column in EXPECTED_COLUMNS
        )

        connection.execute(f"""
            CREATE TABLE IF NOT EXISTS raw_transactions (
                {column_definitions},
                source_file VARCHAR,
                source_row_number BIGINT
            )
        """)

        for path in files:
            baseline = log[path.name]

            checksum_before = sha256(path)
            expected_checksum = baseline["checksum_before"].upper()

            if checksum_before != expected_checksum:
                raise RuntimeError(
                    f"Original checksum mismatch: {path.name}"
                )

            original_rows = int(baseline["original_rows"])

            if original_rows < 0:
                raise ValueError(
                    f"Invalid original row count: {path.name}"
                )

            already_loaded = verify_existing_file(
                connection,
                path.name,
                original_rows,
            )

            loaded_this_run = 0

            if not already_loaded:
                batch = []

                for values in read_csv(path):
                    batch.append(values)

                    if len(batch) >= 1000:
                        connection.executemany(INSERT_SQL, batch)
                        loaded_this_run += len(batch)
                        batch.clear()

                if batch:
                    connection.executemany(INSERT_SQL, batch)
                    loaded_this_run += len(batch)

            checksum_after = sha256(path)

            if checksum_after != checksum_before:
                raise RuntimeError(
                    f"Source file changed during ingestion: {path.name}"
                )

            verified = verify_existing_file(
                connection,
                path.name,
                original_rows,
            )

            if not verified:
                raise RuntimeError(
                    f"Database verification failed: {path.name}"
                )

            if already_loaded:
                loaded_rows = original_rows
                action = "Already loaded - verified"
            else:
                loaded_rows = loaded_this_run
                action = "Newly loaded - verified"

            difference = original_rows - loaded_rows

            if difference != 0:
                raise RuntimeError(
                    f"Reconciliation failed: {path.name}"
                )

            log[path.name].update({
                "loaded_rows": loaded_rows,
                "set_aside_rows": 0,
                "reconciliation_diff": difference,
                "checksum_after": checksum_after,
                "checksum_match": "True",
                "status": action,
            })

            results.append({
                "file": path.name,
                "original": original_rows,
                "loaded": loaded_rows,
                "difference": difference,
                "action": action,
            })

        connection.execute("COMMIT")

    except Exception:
        connection.execute("ROLLBACK")
        raise

    finally:
        connection.close()

    write_load_log([
        log[path.name] for path in files
    ])

    print("\nRAW INGESTION SUMMARY")
    print("-" * 80)

    for result in results:
        print(
            f"{result['file']}: "
            f"original={result['original']}, "
            f"loaded={result['loaded']}, "
            f"difference={result['difference']}, "
            f"action={result['action']}"
        )

    print("-" * 80)
    print("Total files:", len(results))
    print("Total original rows:", sum(r["original"] for r in results))
    print("Total loaded rows:", sum(r["loaded"] for r in results))
    print("All files verified: True")


if __name__ == "__main__":
    main()
