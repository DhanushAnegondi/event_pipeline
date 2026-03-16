# Event Pipeline — Project Instructions

## Project Overview

End-to-end analytics data platform ingesting raw events and transactions, transforming them into a star schema, and serving analytics-ready datasets.

**Stack:** Python · SQL · Apache Airflow · dbt · Snowflake (local: DuckDB) · FastAPI

## Architecture

```
Source Data (JSON/CSV/API)
  → Airflow DAGs (orchestration)
    → Snowflake RAW_SCHEMA (raw layer)
      → dbt staging/ (stg_events, stg_orders, stg_users)
        → dbt core/ (fact_events, fact_orders, dim_users, dim_date)
          → analytics/queries.sql (KPIs)
```

**Two ingestion modes:**
- Daily batch (`ingestion_dag.py`) — loads from S3/local files via `COPY INTO`
- 5-min micro-batch (`realtime_ingestion_dag.py`) — polls FastAPI at `localhost:8000/events/stream`
- Transformation (`transformation_dag.py`) — runs dbt models + tests

## Repository Structure

```
airflow/dags/
  ingestion_dag.py          # Daily batch: S3 → Snowflake RAW_SCHEMA
  realtime_ingestion_dag.py # Micro-batch: FastAPI → Snowflake
  transformation_dag.py     # dbt run + dbt test

dbt_project/models/
  staging/                  # Views: stg_events, stg_orders, stg_users
  core/                     # Tables: fact_events, fact_orders, dim_users, dim_date

scripts/
  generate_events.py        # Generates mock_data/events/ JSON
  generate_transactions.py  # Generates mock_data/transactions/ CSV
  mock_api.py               # FastAPI server (real-time event stream)
  consume_api.py            # Poller: saves API data locally
  setup_snowflake.sql       # Snowflake DDL (schemas, stages, file formats)

analytics/queries.sql       # Business KPI queries (DAU, funnel, revenue)
mock_data/                  # Synthetic JSON events and CSV transactions
```

## Snowflake Schema Layers

| Layer | Schema | Purpose |
|---|---|---|
| Raw | `RAW_SCHEMA` | Unmodified source data, append-only |
| Staging | `STAGING` | Typed, cleaned views (dbt staging models) |
| Analytics | `ANALYTICS` | Star schema tables for BI (dbt core models) |

## Airflow Conventions

- Snowflake connection ID: `snowflake_default`
- S3 stage: `@ANALYTICS_DB.RAW_SCHEMA.S3_RAW_STAGE`
- File format names: `JSON_FORMAT`, `CSV_FORMAT`
- Date templating uses Airflow's `{{ ds_nodash }}` for partitioned file paths
- `catchup=True` on batch DAG — always backfill-safe
- `max_active_runs=1` — no concurrent runs on the same DAG

## dbt Conventions

- `staging/` models → materialized as **views** in `STAGING` schema
- `core/` models → materialized as **tables** in `ANALYTICS` schema
- dbt project name: `analytics_platform`
- Data quality enforced via dbt tests: `unique`, `not_null`, `accepted_values`
- Run tests via `transformation_dag.py` after every model run

## Development Rules

- Never hardcode Snowflake credentials — use Airflow connections or env vars
- All SQL uses Snowflake dialect — avoid DuckDB-only functions in production paths
- New dbt models must have a corresponding entry in `schema.yml` with at minimum `unique` and `not_null` tests on primary keys
- Staging models prefix: `stg_` — Core models prefix: `fact_` or `dim_`
- Airflow tasks should be idempotent — use `ON_ERROR = 'CONTINUE'` or `SKIP_FILE` to handle reruns safely

## Local Development

```bash
# Setup
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# Generate mock data
python scripts/generate_events.py
python scripts/generate_transactions.py

# Start real-time API
uvicorn scripts.mock_api:app --reload  # → localhost:8000/events/stream

# Airflow
export AIRFLOW_HOME=$(pwd)/airflow
airflow webserver -p 8080 &
airflow scheduler &
```

## Key Skills for This Project

| Task | Skill |
|---|---|
| Writing/debugging Python pipeline code | `everything-claude-code:python-patterns` |
| SQL query optimization | `everything-claude-code:postgres-patterns` |
| Backend/API work (FastAPI) | `everything-claude-code:backend-patterns` |
| API design | `everything-claude-code:api-design` |
| Security (secrets, env vars) | `everything-claude-code:security-review` |
| Debugging DAG/pipeline failures | `superpowers:systematic-debugging` |
| Planning new pipeline features | `superpowers:writing-plans` |

## Business KPIs (analytics/queries.sql)

- Daily Active Users (DAU)
- Conversion Funnel: View → Cart → Checkout → Purchase
- Revenue Trends
