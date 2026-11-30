import os
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_repeated_load_inserts_once_and_records_each_rejection(monkeypatch):
    monkeypatch.syspath_prepend(str(PROJECT_ROOT / "scripts"))
    from inspect_batch import TEST_BATCH
    from load_batch import file_sha256, load_batch

    password = os.environ.get("POSTGRES_PASSWORD")
    if password is None:
        password = next(
            line.split("=", 1)[1]
            for line in (PROJECT_ROOT / ".env").read_text(encoding="ascii").splitlines()
            if line.startswith("POSTGRES_PASSWORD=")
        )

    conninfo = make_conninfo(
        host="127.0.0.1",
        port=5434,
        dbname="fintech_risk_test",
        user="fintech_admin",
        password=password,
        connect_timeout=5,
    )
    checksum = file_sha256(TEST_BATCH.source_file)

    with psycopg.connect(conninfo, autocommit=True) as connection:
        with connection.transaction(force_rollback=True):
            # Start the fixture from zero, even after a previous manual run.
            connection.execute(
                "DELETE FROM raw.transactions WHERE source_file_sha256 = %s",
                (checksum,),
            )

            first_run, *first_counts = load_batch(connection, TEST_BATCH)
            assert first_counts == [2, 1, 1]  # selected, inserted, rejected

            # The outer test transaction keeps the temporary table alive.
            connection.execute("DROP TABLE pg_temp.batch_stage")

            second_run, *second_counts = load_batch(connection, TEST_BATCH)
            assert second_counts == [2, 0, 1]
            assert first_run != second_run

            accepted = connection.execute(
                """
                SELECT source_record_no, amount_paid
                FROM raw.transactions
                WHERE source_file_sha256 = %s
                """,
                (checksum,),
            ).fetchall()
            assert accepted == [(1, 25)]

            rejections = connection.execute(
                """
                SELECT run_id, source_record_no, rejection_reason
                FROM raw.ingestion_rejections
                WHERE run_id IN (%s, %s)
                ORDER BY run_id
                """,
                (first_run, second_run),
            ).fetchall()
            assert rejections == [
                (first_run, 2, "Amount Paid: invalid decimal amount"),
                (second_run, 2, "Amount Paid: invalid decimal amount"),
            ]