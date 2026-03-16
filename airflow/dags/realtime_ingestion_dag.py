from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.snowflake.operators.snowflake import SnowflakeSqlApiOperator as SnowflakeOperator

# Import the fetch function directly from the script
import os
import sys  # noqa: E402
_SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts")
sys.path.insert(0, _SCRIPTS_DIR)
from consume_api import fetch_and_save_events  # noqa: E402

default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=1),  # Shorter retry for real-time
}

with DAG(
    "realtime_ingestion_pipeline",
    default_args=default_args,
    description="A micro-batch DAG that pulls from the real-time API and pushes to Snowflake",
    schedule="*/5 * * * *",  # Run every 5 minutes (micro-batching pattern)
    start_date=datetime(2026, 2, 19),
    catchup=False,
    max_active_runs=1,
    tags=["ingestion", "real-time", "analytics-platform"],
) as dag:

    # 1. Fetch from the API and write to local landing zone
    fetch_api_data = PythonOperator(
        task_id="fetch_events_from_api",
        python_callable=fetch_and_save_events,
    )

    # 2. Ingest into Snowflake Raw Schema
    # Note: We use a wildcard (*) and the ON_ERROR='CONTINUE' to load new files.
    # In a real environment, Snowflake Snowpipe is the native tool for this,
    # but for Airflow orchestration, sweeping the landing zone is common.
    ingest_to_snowflake = SnowflakeOperator(
        task_id="ingest_realtime_events_to_raw",
        snowflake_conn_id="snowflake_default",
        sql="""
            COPY INTO ANALYTICS_DB.RAW_SCHEMA.RAW_EVENTS (raw_data, file_name, loaded_at)
            FROM (
                SELECT
                    $1,
                    metadata$filename,
                    CURRENT_TIMESTAMP()
                FROM @ANALYTICS_DB.RAW_SCHEMA.S3_RAW_STAGE/events_realtime/
            )
            FILE_FORMAT = (FORMAT_NAME = 'ANALYTICS_DB.RAW_SCHEMA.JSON_FORMAT')
            ON_ERROR = 'CONTINUE';
        """,
    )

    fetch_api_data >> ingest_to_snowflake
