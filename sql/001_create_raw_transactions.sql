CREATE SCHEMA IF NOT EXISTS raw;

CREATE TABLE IF NOT EXISTS raw.transactions (
    source_file_sha256  text      NOT NULL,
    source_record_no    bigint    NOT NULL CHECK (source_record_no >= 1),
    transaction_time    timestamp NOT NULL,
    sender_bank         text      NOT NULL,
    sender_account      text      NOT NULL,
    receiver_bank       text      NOT NULL,
    receiver_account    text      NOT NULL,
    amount_received     numeric   NOT NULL,
    receiving_currency  text      NOT NULL,
    amount_paid         numeric   NOT NULL,
    payment_currency    text      NOT NULL,
    payment_format      text      NOT NULL,
    is_laundering       boolean   NOT NULL,

    PRIMARY KEY (source_file_sha256, source_record_no)
);