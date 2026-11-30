import csv
import hashlib
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal, InvalidOperation

import psycopg

from inspect_batch import (
    BATCH_DATE,
    PAYMENT_CURRENCY,
    PROJECT_ROOT,
    batch_from_args,
    belongs_to_batch,
)


CHUNK_SIZE = 10_000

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

TEXT_FIELDS = {
    1: "From Bank",
    2: "Sender Account",
    3: "To Bank",
    4: "Receiver Account",
    6: "Receiving Currency",
    8: "Payment Currency",
    9: "Payment Format",
}


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


@contextmanager
def track_run(connection, checksum):
    run_id = connection.execute(
        """
        INSERT INTO raw.ingestion_runs (
            source_file_sha256, batch_date, payment_currency
        )
        VALUES (%s, %s, %s)
        RETURNING run_id
        """,
        (checksum, BATCH_DATE.replace("/", "-"), PAYMENT_CURRENCY),
    ).fetchone()[0]

    try:
        with connection.transaction():
            yield run_id
    except Exception as error:
        connection.execute(
            """
            UPDATE raw.ingestion_runs
            SET status = 'failed',
                finished_at = clock_timestamp(),
                inserted_rows = 0,
                error_message = %s
            WHERE run_id = %s
            """,
            (str(error), run_id),
        )
        raise


def parse_amount(value, field):
    try:
        amount = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"{field}: invalid decimal amount") from None

    if not amount.is_finite():
        raise ValueError(f"{field}: amount must be finite")

    if amount.adjusted() >= 131072 or amount.as_tuple().exponent < -16383:
        raise ValueError(f"{field}: amount exceeds PostgreSQL numeric limits")

    return amount


def parse_transaction(row, checksum, record_no):
    if len(row) != len(EXPECTED_HEADER):
        raise ValueError(f"Expected 11 columns, found {len(row)}")

    try:
        timestamp = datetime.strptime(row[0], "%Y/%m/%d %H:%M")
    except ValueError:
        raise ValueError("Timestamp: expected YYYY/MM/DD HH:MM") from None

    for index, field in TEXT_FIELDS.items():
        if not row[index].strip():
            raise ValueError(f"{field}: empty value")
        if "\x00" in row[index]:
            raise ValueError(f"{field}: contains a null character")

    amount_received = parse_amount(row[5], "Amount Received")
    amount_paid = parse_amount(row[7], "Amount Paid")

    if row[10] not in ("0", "1"):
        raise ValueError("Is Laundering: expected 0 or 1")

    return (
        checksum, record_no, timestamp,
        row[1], row[2], row[3], row[4],
        amount_received, row[6], amount_paid, row[8],
        row[9], row[10] == "1",
    )


def write_chunk(cursor, transactions, rejections):
    if transactions:
        with cursor.copy(f"COPY batch_stage ({COLUMNS}) FROM STDIN") as copy:
            for transaction in transactions:
                copy.write_row(transaction)
        transactions.clear()

    if rejections:
        with cursor.copy(
            "COPY raw.ingestion_rejections "
            "(run_id, source_record_no, rejection_reason) FROM STDIN"
        ) as copy:
            for rejection in rejections:
                copy.write_row(rejection)
        rejections.clear()


def load_batch(connection, batch):
    checksum = file_sha256(batch.source_file)
    selected = 0
    rejected = 0
    transactions = []
    rejections = []

    with track_run(connection, checksum) as run_id, connection.cursor() as cursor:
        cursor.execute(
            "CREATE TEMP TABLE batch_stage "
            "(LIKE raw.transactions) ON COMMIT DROP"
        )

        with batch.source_file.open(encoding="utf-8-sig", newline="") as source:
            reader = csv.reader(source, strict=True)
            if next(reader, None) != EXPECTED_HEADER:
                raise ValueError("Unexpected CSV header")

            for record_no, row in enumerate(reader, start=1):
                if not belongs_to_batch(row, record_no):
                    continue

                selected += 1
                try:
                    transaction = parse_transaction(row, checksum, record_no)
                except ValueError as error:
                    rejections.append((run_id, record_no, str(error)))
                    rejected += 1
                else:
                    transactions.append(transaction)

                if len(transactions) + len(rejections) >= CHUNK_SIZE:
                    write_chunk(cursor, transactions, rejections)

        write_chunk(cursor, transactions, rejections)

        if selected != batch.expected_rows:
            raise ValueError(f"Expected {batch.expected_rows} rows, selected {selected}")

        cursor.execute(f"""
            INSERT INTO raw.transactions ({COLUMNS})
            SELECT {COLUMNS} FROM batch_stage
            ON CONFLICT (source_file_sha256, source_record_no) DO NOTHING
        """)
        inserted = cursor.rowcount

        cursor.execute(
            """
            UPDATE raw.ingestion_runs
            SET status = 'succeeded',
                finished_at = clock_timestamp(),
                selected_rows = %s,
                inserted_rows = %s,
                rejected_rows = %s
            WHERE run_id = %s
            """,
            (selected, inserted, rejected, run_id),
        )

    return run_id, selected, inserted, rejected


def main():
    batch = batch_from_args()
    password = next(
        line.split("=", 1)[1]
        for line in (PROJECT_ROOT / ".env").read_text(encoding="ascii").splitlines()
        if line.startswith("POSTGRES_PASSWORD=")
    )

    with psycopg.connect(
        host="127.0.0.1",
        port=5434,
        dbname=batch.database,
        user="fintech_admin",
        password=password,
        connect_timeout=5,
        autocommit=True,
    ) as connection:
        run_id, selected, inserted, rejected = load_batch(connection, batch)

    print(
        f"Run ID: {run_id} | Selected: {selected} | "
        f"Inserted: {inserted} | Rejected: {rejected}"
    )


if __name__ == "__main__":
    main()