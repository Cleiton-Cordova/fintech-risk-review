# Fintech Risk Review

A data engineering project that uses synthetic IBM AML transactions to explore
which 20 euro payments an analyst should review each day.

## Run PostgreSQL locally

Start Docker Desktop and open PowerShell in the project directory.

1. Create a `.env` file with `POSTGRES_PASSWORD` set to a local password.
2. Start PostgreSQL:

   ```powershell
   docker compose up -d postgres
   ```

3. Verify the database connection from inside the container:

   ```powershell
   docker compose exec postgres psql -U fintech_admin -d fintech_risk -c "SELECT current_database(), current_user;"
   ```

   Expected result: `fintech_risk | fintech_admin`.