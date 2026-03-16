# Event Pipeline — Session Notes

## Overview

This document covers the full audit, bug fixes, compatibility upgrades, and run/stop procedures carried out on the Event Pipeline project in this session.

---

## 1. Project Review & Bug Audit

A systematic review of all pipeline components was performed before making any changes:

- All Airflow DAGs (`ingestion_dag.py`, `realtime_ingestion_dag.py`, `transformation_dag.py`)
- All scripts (`generate_events.py`, `generate_transactions.py`, `mock_api.py`, `consume_api.py`)
- All dbt models (staging + core) and their `schema.yml` files
- `analytics/queries.sql`, `dbt_project.yml`, `scripts/setup_snowflake.sql`

---

## 2. Bugs Found & Fixed

### Bug 1 — Silent failure in `consume_api.py` (CRITICAL)

**File:** `scripts/consume_api.py:34`

**Problem:** The `except` block caught `requests.exceptions.RequestException`, printed the error, and returned `None`. When this function runs as an Airflow `PythonOperator`, returning `None` signals **success** to Airflow. The downstream Snowflake `COPY INTO` task would then run against an empty landing zone with no indication anything went wrong.

**Fix:** Added `raise` after the print so the exception propagates and Airflow correctly marks the task as failed.

```python
# Before
except requests.exceptions.RequestException as e:
    print(f"Error fetching from API: {e}")

# After
except requests.exceptions.RequestException as e:
    print(f"Error fetching from API: {e}")
    raise
```

---

### Bug 2 — Hardcoded absolute paths in DAGs (HIGH)

**Files:** `airflow/dags/realtime_ingestion_dag.py:8`, `airflow/dags/transformation_dag.py:6`

**Problem:** Both DAGs hardcoded the developer's machine path (`/Users/dhanushchandra/Downloads/Event_pipeline/...`). These would immediately fail on any other machine, Airflow worker, or CI/CD environment.

**Fix:** Replaced with dynamic `os.path` resolution relative to the DAG file's own location.

```python
# realtime_ingestion_dag.py — Before
sys.path.insert(0, "/Users/dhanushchandra/Downloads/Event_pipeline/scripts")

# After
import os
_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts")
sys.path.insert(0, _SCRIPTS_DIR)

# transformation_dag.py — Before
DBT_DIR = "/Users/dhanushchandra/Downloads/Event_pipeline/dbt_project"

# After
import os
DBT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dbt_project")
```

---

### Bug 3 — Referential integrity broken across all scripts (CRITICAL)

**Files:** `scripts/generate_events.py`, `scripts/generate_transactions.py`, `scripts/mock_api.py`

**Problem:** Each script generated its own independent `USER_IDS` list at module load time:
- `generate_events.py` → 200 random UUIDs (new on every run)
- `generate_transactions.py` → 200 different random UUIDs (new on every run)
- `mock_api.py` → Sequential strings `user_1` through `user_200`

**Verified impact:** Running a cross-file join confirmed **0 out of 186 orders matched any user** and **0 out of 197 events matched any user** in `users.csv`. The dbt `relationships` test on `fact_orders.user_id → dim_users.user_id` would fail for every single row.

**Fix (3 parts):**

1. **`generate_transactions.py`** — Made the canonical source of truth. Always rewrites `users.csv` on every run (removed the `if not os.path.exists` guard that was keeping stale UUIDs).

2. **`generate_events.py`** — Added `_load_user_ids()` that reads `user_id` from `mock_data/transactions/users.csv` if it exists, falling back to generating UUIDs.

3. **`mock_api.py`** — Same `_load_user_ids()` pattern so real-time events use the same user pool as batch events.

```python
def _load_user_ids() -> list:
    users_csv = os.path.join(os.path.dirname(__file__), "..", "mock_data", "transactions", "users.csv")
    if os.path.exists(users_csv):
        with open(users_csv, newline="") as f:
            return [row["user_id"] for row in csv.DictReader(f)]
    return [str(uuid.uuid4()) for _ in range(200)]

USER_IDS = _load_user_ids()
```

**After fix:** 186/186 orders and 197/197 events matched users.

---

### Bug 4 — `NUM_TRANSACTIONS = 500` was unreachable (MEDIUM)

**File:** `scripts/generate_transactions.py:50`

**Problem:** The generation loop used `timedelta(minutes=random.randint(5, 120))` between records. With an average interval of ~62.5 minutes, only ~23 transactions could fit in a 24-hour window. `NUM_TRANSACTIONS = 500` was never the limiting factor — the time window always ran out first. The script was silently generating only ~23 records instead of 500.

**Fix:** Changed interval from minutes to seconds so `NUM_TRANSACTIONS` is actually respected.

```python
# Before — ~23 records per day max
current_time += timedelta(minutes=random.randint(5, 120))

# After — up to 2880 records per day, NUM_TRANSACTIONS=500 is the real limit
current_time += timedelta(seconds=random.randint(30, 300))
```

---

### Bug 5 — Missing `profiles.yml` for dbt (HIGH)

**File:** `dbt_project/profiles.yml` (created)

**Problem:** `transformation_dag.py` runs `dbt run --profiles-dir .` inside `dbt_project/`, but no `profiles.yml` existed there. dbt would fail immediately with a "profile not found" error.

**Fix:** Created `dbt_project/profiles.yml` reading all Snowflake credentials from environment variables (no hardcoded secrets).

```yaml
analytics_platform:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      password: "{{ env_var('SNOWFLAKE_PASSWORD') }}"
      role: "{{ env_var('SNOWFLAKE_ROLE', 'SYSADMIN') }}"
      database: ANALYTICS_DB
      warehouse: "{{ env_var('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH') }}"
      schema: RAW_SCHEMA
      threads: 4
```

---

### Bug 6 — dbt schema name mismatch (HIGH)

**File:** `dbt_project/macros/generate_schema_name.sql` (created)

**Problem:** `dbt_project.yml` sets `+schema: analytics` for core models and `+schema: staging` for staging models. By default, dbt appends the custom schema to the profile's target schema (e.g., `RAW_SCHEMA_ANALYTICS`). But `setup_snowflake.sql` creates schemas named `ANALYTICS_SCHEMA` and `STAGING_SCHEMA`, which `analytics/queries.sql` also references. The schemas would never match without a custom macro.

**Fix:** Created `dbt_project/macros/generate_schema_name.sql` with an explicit mapping:

```sql
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- set schema_map = {
        'analytics': 'ANALYTICS_SCHEMA',
        'staging': 'STAGING_SCHEMA'
    } -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif custom_schema_name in schema_map -%}
        {{ schema_map[custom_schema_name] }}
    {%- else -%}
        {{ custom_schema_name | trim | upper }}
    {%- endif -%}
{%- endmacro %}
```

---

## 3. Running the Project

### How it was run

**Step 1 — Generate mock data**
```bash
source venv/bin/activate
python scripts/generate_transactions.py   # creates users.csv + orders CSV
python scripts/generate_events.py         # creates events JSON (reads user IDs from users.csv)
```

**Step 2 — Start the real-time mock API**
```bash
uvicorn scripts.mock_api:app --port 8000
# Runs at http://localhost:8000
# GET /health — health check
# GET /events/stream?batch_size=500 — returns synthetic events
```

**Step 3 — Test the real-time consumer**
```bash
python scripts/consume_api.py
# Polls localhost:8000/events/stream and saves to mock_data/events_realtime/
```

**Step 4 — Start Airflow**
```bash
AIRFLOW_HOME=/Users/dhanushchandra/Downloads/Event_pipeline/airflow airflow standalone
# UI at http://localhost:8080
# Username: admin
# Password: QBrePv4mNrU2y8uA  (auto-generated, stored in airflow/simple_auth_manager_passwords.json.generated)
```

---

## 4. Airflow 3.x Compatibility Fixes

The installed version was `apache-airflow==3.0.6`, which introduced several breaking changes from 2.x. The following fixes were required to get the project running:

### Fix A — Broken install due to namespace package collision

**Problem:** The project's local `airflow/` directory (the `AIRFLOW_HOME` folder containing `dags/`, `logs/`, `airflow.cfg`) has no `__init__.py`, making Python 3 treat it as a namespace package. When pip installed `apache-airflow-core`, it merged both the local `airflow/` directory and the site-packages `airflow/` into one namespace. This caused pip to skip writing root-level files like `__main__.py`, `settings.py`, etc. — meaning the `airflow` CLI binary was never created in `venv/bin/`.

**Fix:** Reinstalled `apache-airflow-core` from outside the project directory (`/tmp`) so pip wrote the files without the namespace collision:
```bash
cd /tmp && pip install --force-reinstall --no-deps apache-airflow-core==3.0.6
```

### Fix B — `SnowflakeOperator` removed in provider v6

**Files:** `airflow/dags/ingestion_dag.py`, `airflow/dags/realtime_ingestion_dag.py`

`SnowflakeOperator` was removed in `apache-airflow-providers-snowflake` v6. Replaced with alias import:
```python
# Before
from airflow.providers.snowflake.operators.snowflake import SnowflakeOperator

# After
from airflow.providers.snowflake.operators.snowflake import SnowflakeSqlApiOperator as SnowflakeOperator
```

### Fix C — `schedule_interval` renamed to `schedule`

**Files:** All three DAGs

Airflow 3.x removed the `schedule_interval` parameter from the `DAG` constructor. Renamed in all DAGs:
```python
# Before
schedule_interval="@daily"

# After
schedule="@daily"
```

### Fix D — `auth_manager` config updated

**File:** `airflow/airflow.cfg:51`

Airflow 3.x removed Flask AppBuilder (FAB). Updated to the new built-in `SimpleAuthManager`:
```ini
# Before
auth_manager = airflow.auth.managers.fab.fab_auth_manager.FabAuthManager

# After
auth_manager = airflow.api_fastapi.auth.managers.simple.simple_auth_manager.SimpleAuthManager
```

### Fix E — `[api_auth]` section required

**File:** `airflow/airflow.cfg` (appended)

Airflow 3.x requires two new config keys for the JWT-based API auth system. Without them the api-server crashes on startup, and login returns 500:
```ini
[api_auth]
jwt_secret = <32-byte hex token>
jwt_issuer = airflow
```

The `jwt_issuer` was particularly important — without it, Airflow internally set `iss: None`, which PyJWT 2.11 then rejected with `TypeError: Issuer (iss) must be a string`.

---

## 5. Stopping the Project

To stop all running components:

```bash
pkill -f "airflow"   # stops Airflow standalone (api-server, scheduler, dag-processor, triggerer)
pkill -f "uvicorn"   # stops the mock FastAPI server
```

Verify everything is stopped:
```bash
ps aux | grep -E "airflow|uvicorn" | grep -v grep
# Should return nothing
```

To restart later:
```bash
source venv/bin/activate

# Start mock API (terminal 1 or background)
uvicorn scripts.mock_api:app --port 8000 &

# Start Airflow (terminal 2 or background)
AIRFLOW_HOME=/Users/dhanushchandra/Downloads/Event_pipeline/airflow airflow standalone
```

---

## 6. Summary of All Files Changed or Created

| File | Action | Reason |
|---|---|---|
| `scripts/consume_api.py` | Modified | Added `raise` to propagate API failures to Airflow |
| `scripts/generate_events.py` | Modified | Load user IDs from `users.csv` for referential integrity |
| `scripts/generate_transactions.py` | Modified | Always rewrite `users.csv`; fix time interval for NUM_TRANSACTIONS |
| `scripts/mock_api.py` | Modified | Load user IDs from `users.csv` for consistency with batch pipeline |
| `airflow/dags/ingestion_dag.py` | Modified | Fix `SnowflakeOperator` import; rename `schedule_interval` |
| `airflow/dags/realtime_ingestion_dag.py` | Modified | Fix hardcoded path; fix `SnowflakeOperator` import; rename `schedule_interval` |
| `airflow/dags/transformation_dag.py` | Modified | Fix hardcoded `DBT_DIR` path; rename `schedule_interval` |
| `airflow/airflow.cfg` | Modified | Update `auth_manager`; add `[api_auth]` section with `jwt_secret` and `jwt_issuer` |
| `dbt_project/profiles.yml` | Created | dbt needs this to connect to Snowflake; reads from env vars |
| `dbt_project/macros/generate_schema_name.sql` | Created | Map dbt custom schemas to correct Snowflake schema names |
| `~/.claude/settings.json` | Modified | Added `Bash(*)` to auto-allow list per user request |
