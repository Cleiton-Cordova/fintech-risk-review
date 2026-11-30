import csv
import hashlib

import psycopg

from inspect_batch import BATCH_DATE, PAYMENT_CURRENCY, PROJECT_ROOT, SOURCE_FILE


EXPECTED_ROWS = 257_807
EXPECTED_HEADER = [
    "Timestamp", "From Bank", "Account", "To Bank", "Account",
    "Amount Received", "Receiving Currency", "Amount Paid",
    "Payment Currency", "Payment Format", "Is Laundering",
]

COLUMNS = (
    "source_file_sha256, source_record_no, transaction_time, "
    "sender_bank, sender_account, receiver_bank, receiver_account, "
    "amount_received, receiving_currency, amount_paid, payment_currency, "
    "payment_format, is_laundering"
)


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    password = next(
        line.split("=", 1)[1]
        for line in (PROJECT_ROOT / ".env").read_text(encoding="ascii").splitlines()
        if line.startswith("POSTGRES_PASSWORD=")
    )
    checksum = file_sha256(SOURCE_FILE)
    selected = 0

    with psycopg.connect(
        host="127.0.0.1",
        port=5434,
        dbname="fintech_risk",
        user="fintech_admin",
        password=password,
        connect_timeout=5,
    ) as connection, connection.cursor() as cursor:
        cursor.execute(
            "CREATE TEMP TABLE batch_stage (LIKE raw.transactions) ON COMMIT DROP"
        )

        with SOURCE_FILE.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source)
            if next(reader, None) != EXPECTED_HEADER:
                raise ValueError("Unexpected CSV header")

            with cursor.copy(f"COPY batch_stage ({COLUMNS}) FROM STDIN") as copy:
                for record_no, row in enumerate(reader, start=1):
                    if not row:
                        continue
                    if len(row) != len(EXPECTED_HEADER):
                        raise ValueError(f"Unexpected column count at record {record_no}")
                    if row[0].split()[0] != BATCH_DATE or row[8] != PAYMENT_CURRENCY:
                        continue
                    if row[10] not in ("0", "1"):
                        raise ValueError(f"Invalid laundering label at record {record_no}")

                    copy.write_row((checksum, record_no, *row[:10], row[10] == "1"))
                    selected += 1

        if selected != EXPECTED_ROWS:
            raise ValueError(f"Expected {EXPECTED_ROWS} rows, selected {selected}")

        cursor.execute(f"""
            INSERT INTO raw.transactions ({COLUMNS})
            SELECT {COLUMNS} FROM batch_stage
            ON CONFLICT (source_file_sha256, source_record_no) DO NOTHING
        """)
        inserted = cursor.rowcount

    print(f"Selected: {selected} | Inserted: {inserted}")


if __name__ == "__main__":
    main()
    