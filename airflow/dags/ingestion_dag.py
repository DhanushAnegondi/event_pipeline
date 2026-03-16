from datetime import datetime, timedelta
from airflow import DAG
from airflow.providers.snowflake.operators.snowflake import SnowflakeSqlApiOperator as SnowflakeOperator

# For a true production pipeline, S3 to Snowflake is often done via the COPY INTO command
# handled natively by Snowflake.

default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email_on_failure": False,  # Set to true in prod
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

# Define the DAG using the context manager
with DAG(
    "ingestion_pipeline",
    default_args=default_args,
    description="A DAG to ingest raw events and transactions from S3 into Snowflake Raw Schema",
    schedule="@daily",
    start_date=datetime(2026, 2, 19),  # Run from yesterday
    catchup=True,  # Enable backfills
    max_active_runs=1,
    tags=["ingestion", "analytics-platform"],
) as dag:

    # 1. Event Data Ingestion (JSON)
    # Copies the JSON payload into the variant column
    ingest_events_to_snowflake = SnowflakeOperator(
        task_id="ingest_events_to_raw",
        snowflake_conn_id="snowflake_default",
        sql="""
            COPY INTO ANALYTICS_DB.RAW_SCHEMA.RAW_EVENTS (raw_data, file_name, loaded_at)
            FROM (
                SELECT
                    $1,
                    metadata$filename,
                    CURRENT_TIMESTAMP()
                FROM @ANALYTICS_DB.RAW_SCHEMA.S3_RAW_STAGE/events/events_{{ ds_nodash }}.json
            )
            FILE_FORMAT = (FORMAT_NAME = 'ANALYTICS_DB.RAW_SCHEMA.JSON_FORMAT')
            ON_ERROR = 'CONTINUE';
        """,
    )

    # 2. Orders Ingestion (CSV)
    ingest_orders_to_snowflake = SnowflakeOperator(
        task_id="ingest_orders_to_raw",
        snowflake_conn_id="snowflake_default",
        sql="""
            COPY INTO ANALYTICS_DB.RAW_SCHEMA.RAW_ORDERS (
                order_id, user_id, product_id, quantity, total_amount,
                order_date, status, file_name, loaded_at
            )
            FROM (
                SELECT
                    $1, $2, $3, $4, $5, $6, $7,
                    metadata$filename, CURRENT_TIMESTAMP()
                FROM @ANALYTICS_DB.RAW_SCHEMA.S3_RAW_STAGE/transactions/orders_{{ ds_nodash }}.csv
            )
            FILE_FORMAT = (FORMAT_NAME = 'ANALYTICS_DB.RAW_SCHEMA.CSV_FORMAT')
            ON_ERROR = 'SKIP_FILE';
        """,
    )

    # 3. Users Ingestion (CSV Snapshot)
    # Users might just be a full snapshot load, so we TRUNCATE first, or handle upserts downstream.
    # In this pattern, we keep it simple by appending and using dbt for dedupping.
    ingest_users_to_snowflake = SnowflakeOperator(
        task_id="ingest_users_to_raw",
        snowflake_conn_id="snowflake_default",
        sql="""
            COPY INTO ANALYTICS_DB.RAW_SCHEMA.RAW_USERS (
                user_id, first_name, last_name, email, signup_date, file_name, loaded_at
            )
            FROM (
                SELECT
                    $1, $2, $3, $4, $5,
                    metadata$filename, CURRENT_TIMESTAMP()
                FROM @ANALYTICS_DB.RAW_SCHEMA.S3_RAW_STAGE/transactions/users.csv
            )
            FILE_FORMAT = (FORMAT_NAME = 'ANALYTICS_DB.RAW_SCHEMA.CSV_FORMAT')
            ON_ERROR = 'SKIP_FILE';
        """,
    )

    # We can add parallel execution of these tasks
    [ingest_events_to_snowflake, ingest_orders_to_snowflake, ingest_users_to_snowflake]
