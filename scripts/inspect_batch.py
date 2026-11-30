import csv
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SOURCE_FILE = PROJECT_ROOT / "data" / "raw" / "HI-Small_Trans.csv"
BATCH_DATE = "2022/09/01"
PAYMENT_CURRENCY = "Euro"


def main():
    batch_count = 0

    with SOURCE_FILE.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        header = next(reader)
        timestamp_col = header.index("Timestamp")
        currency_col = header.index("Payment Currency")

        for row in reader:
            if not row:
                continue

            date = row[timestamp_col].split()[0]
            if date == BATCH_DATE and row[currency_col] == PAYMENT_CURRENCY:
                batch_count += 1

    print(f"{BATCH_DATE} | {PAYMENT_CURRENCY} | {batch_count} transactions")


if __name__ == "__main__":
    main()