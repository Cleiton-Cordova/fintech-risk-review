CREATE TABLE raw.ingestion_rejections (
    run_id BIGINT NOT NULL REFERENCES raw.ingestion_runs (run_id),
    source_record_no BIGINT NOT NULL CHECK (source_record_no > 0),
    rejection_reason TEXT NOT NULL,
    PRIMARY KEY (run_id, source_record_no)
);