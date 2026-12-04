# Fintech Risk Review

Fintech Risk Review is a data engineering project that turns synthetic IBM AML
transactions into a daily payment review queue. Python loads the CSV into
PostgreSQL, dbt ranks payments by amount, and Power BI displays the queue
alongside the pilot data quality checks.

![Fintech Risk Review Power BI dashboard](docs/dashboard.webp)

## Pilot results

- Loaded 257,807 EUR transactions for 1 September 2022.
- Reconciled the transaction count and total paid between the CSV and staging.
- Inserted zero duplicate rows when the same batch was rerun.
- Ranked the 20 highest-value payments for analyst review.

## Run PostgreSQL locally

Start Docker Desktop and open PowerShell in the repository root.
Create a `.env` file with `POSTGRES_PASSWORD` set to a local password.

```powershell
docker compose up -d postgres
docker compose exec postgres psql -U fintech_admin -d fintech_risk -c "SELECT current_database(), current_user;"
```

The connection check should return `fintech_risk | fintech_admin`.

## Reproduce the EUR pilot

Run these commands in PowerShell from the repository root, with PostgreSQL
running. Place `HI-Small_Trans.csv` in `data/raw/`.

### Install Python dependencies

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt dbt-core==1.12.7 dbt-postgres==1.11.0
```

### Create the database tables

```powershell
Get-Content -Raw .\sql\001_create_raw_transactions.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U fintech_admin -d fintech_risk
Get-Content -Raw .\sql\002_create_ingestion_runs.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U fintech_admin -d fintech_risk
Get-Content -Raw .\sql\003_create_ingestion_rejections.sql | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U fintech_admin -d fintech_risk
```

### Load and verify the batch

```powershell
.\.venv\Scripts\python.exe .\scripts\inspect_batch.py
.\.venv\Scripts\python.exe .\scripts\load_batch.py
```

The inspection should report 257,807 EUR transactions for 1 September 2022.
A first load into an empty database should insert 257,807 rows. Running the
loader again with the same file should report `Inserted: 0`.

### Build and test the review queue

```powershell
$env:POSTGRES_PASSWORD = (Get-Content -LiteralPath .\.env | Where-Object { $_ -like 'POSTGRES_PASSWORD=*' }) -replace '^POSTGRES_PASSWORD=', ''

.\.venv\Scripts\dbt.exe run --project-dir .\analytics --profiles-dir .\analytics
.\.venv\Scripts\dbt.exe test --project-dir .\analytics --profiles-dir .\analytics --select assert_first_day_review_queue
```

The dbt run builds the staging view and the daily payment review queue.
The pilot test should report `PASS=1` and `ERROR=0`.