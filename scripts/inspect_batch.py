import argparse
import csv
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = PROJECT_ROOT / "data" / "raw" / "HI-Small_Trans.csv"
BATCH_DATE = "2022/09/01"
PAYMENT_CURRENCY = "Euro"


@dataclass(frozen=True)
class Batch:
    source_file: Path
    expected_rows: int
    database: str


PILOT_BATCH = Batch(SOURCE_FILE, 257_807, "fintech_risk")

TEST_BATCH = Batch(
    source_file=PROJECT_ROOT / "tests" / "fixtures" / "invalid_amount.csv",
    expected_rows=2,
    database="fintech_risk_test",
)


def batch_from_args():
    parser = argparse.ArgumentParser(description="Select a transaction batch.")
    parser.add_argument(
        "--test-fixture",
        action="store_true",
        help="Use the two-record test CSV and the test database.",
    )
    args = parser.parse_args()
    return TEST_BATCH if args.test_fixture else PILOT_BATCH


def belongs_to_batch(row, record_no):
    if not row:
        return False

    timestamp_parts = row[0].split()
    if not timestamp_parts:
        raise ValueError(f"Cannot identify date at record {record_no}")

    date_text = timestamp_parts[0]
    if date_text != BATCH_DATE:
        try:
            from datetime import date

            date.fromisoformat(date_text.replace("/", "-"))
        except ValueError:
            raise ValueError(f"Cannot identify date at record {record_no}") from None
        return False

    if len(row) <= 8 or not row[8].strip():
        raise ValueError(f"Cannot identify payment currency at record {record_no}")

    return row[8] == PAYMENT_CURRENCY


def main():
    batch = batch_from_args()
    with batch.source_file.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        next(reader, None)
        selected = sum(
            1
            for record_no, row in enumerate(reader, start=1)
            if belongs_to_batch(row, record_no)
        )

    print(f"{BATCH_DATE} | {PAYMENT_CURRENCY} | {selected} transactions")
    if selected != batch.expected_rows:
        raise ValueError(f"Expected {batch.expected_rows} rows, selected {selected}")


if __name__ == "__main__":
    main()