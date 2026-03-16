import os
from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

# Dbt project directory setup relative to pipeline
DBT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "dbt_project")

default_args = {
    "owner": "data_engineer",
    "depends_on_past": False,
    "email_on_failure": False,  # Configure to True for alerts
    "email_on_retry": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    "transformation_and_quality_pipeline",
    default_args=default_args,
    description="A DAG to run dbt models and data quality tests",
    schedule="@daily",
    start_date=datetime(2026, 2, 19),
    catchup=True,
    max_active_runs=1,
    tags=["transformation", "dbt", "analytics-platform"],
) as dag:

    # 1. Run dbt transformation models
    # This executes the DAG of models defined in the dbt project
    dbt_run = BashOperator(
        task_id="dbt_run_models",
        bash_command=f"cd {DBT_DIR} && dbt run --profiles-dir .",
    )

    # 2. Run dbt tests for data quality observability
    # Enforces unique, not null, acceptable values, and relational integrity
    dbt_test = BashOperator(
        task_id="dbt_test_quality",
        bash_command=f"cd {DBT_DIR} && dbt test --profiles-dir .",
    )

    # 3. Generate documentation (optional, good for visibility)
    dbt_docs = BashOperator(
        task_id="dbt_generate_docs",
        bash_command=f"cd {DBT_DIR} && dbt docs generate --profiles-dir .",
    )

    # Dependencies: In a real environment, this DAG would depend on ingestion_dag
    # completing successfully via an ExternalTaskSensor.
    dbt_run >> dbt_test >> dbt_docs
