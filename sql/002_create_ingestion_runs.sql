CREATE TABLE raw.ingestion_runs (
    run_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_file_sha256 TEXT NOT NULL,
    batch_date DATE NOT NULL,
    payment_currency TEXT NOT NULL,

    started_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'running'
        CHECK (status IN ('running', 'succeeded', 'failed')),

    selected_rows INTEGER CHECK (selected_rows >= 0),
    inserted_rows INTEGER CHECK (inserted_rows >= 0),
    rejected_rows INTEGER CHECK (rejected_rows >= 0),
    error_message TEXT,

    CHECK (inserted_rows + rejected_rows <= selected_rows)
);