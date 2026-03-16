# End-to-End Analytics Data Platform

## Project Overview
This project is an **end-to-end, production-style, analytics data platform** built to ingest raw events and transactions, transform them into a reliable star schema, and serve analytics-ready datasets. 

It aims to solve common data engineering challenges: inconsistent data quality, lack of clear modeling layers, and poorly orchestrated pipelines.

## High-Level Architecture
1. **Source Data**: Synthetic event JSON logs, transaction CSVs, and a **FastAPI real-time event stream**.
2. **Storage (Raw Layer)**: Mocked with local files, designed to easily plug into AWS S3 using `S3ToSnowflakeOperator`. 
3. **Data Warehouse (Snowflake)**: Three logical layers (Raw, Staging, Analytics).
4. **Orchestration (Apache Airflow)**: Airflow DAGs schedule ingestion (both daily batch and 5-min micro-batches), triggering downstream ELT processes.
5. **Transformation (dbt)**: Data is cleaned, typed, and modeled into Fact and Dimension tables using dbt.
6. **Data Quality**: Enforced via dbt tests (`unique`, `not_null`, `accepted_values`) run in the Airflow DAG.

## Tech Stack
* **Cloud & Warehouse**: Snowflake (mocked with DuckDB/Local if no account), AWS S3
* **Streaming/API**: FastAPI, Uvicorn
* **Orchestration**: Apache Airflow
* **Transformation & Quality**: dbt (data build tool)
* **Languages**: Python, SQL

## Repository Structure
```
Event_pipeline/
│
├── airflow/
│   ├── dags/
│   │   ├── ingestion_dag.py         # Loads daily batch data from S3/Local
│   │   ├── realtime_ingestion_dag.py# 5-min micro-batch ingestion of API stream
│   │   └── transformation_dag.py    # Runs dbt models and tests downstream
│
├── dbt_project/
│   ├── dbt_project.yml
│   ├── models/
│   │   ├── staging/                 # Staging views (stg_events, stg_users)
│   │   └── core/                    # Facts and Dimensions (fact_events, dim_users)
│
├── mock_data/                       # Generated synthetic JSON & CSV files
│   ├── events/
│   └── transactions/
│
├── scripts/
│   ├── generate_events.py           # Gen script for JSON raw events
│   ├── generate_transactions.py     # Gen script for CSV orders/users
│   ├── mock_api.py                  # FastAPI server streaming real-time events
│   ├── consume_api.py               # Poller script that saves API data locally
│   └── setup_snowflake.sql          # Snowflake DDL for schemas and stages
│
├── analytics/
│   └── queries.sql                  # Business metric SQL queries
│
└── requirements.txt
```

## How to Run This Project Locally

1. **Environment Setup**
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```

2. **Initialize Airflow**
    ```bash
    export AIRFLOW_HOME=$(pwd)/airflow
    airflow db init
    airflow users create --username admin --firstname Admin --lastname User --role Admin --email admin@example.com
    ```

3. **Generate Synthetic Data**
    ```bash
    python scripts/generate_events.py
    python scripts/generate_transactions.py
    ```

4. **Start the Real-Time API Simulator**
    ```bash
    uvicorn scripts.mock_api:app --reload
    # API runs on localhost:8000/events/stream
    ```

5. **Connect to Snowflake (Optional/Production)**
   * Execute the `scripts/setup_snowflake.sql` file in your Snowflake environment.
   * Add the `snowflake_default` connection in Airflow.
   * Ensure your `~/.dbt/profiles.yml` is configured for your Snowflake instance.

6. **Start Airflow**
    ```bash
    airflow webserver -p 8080 &
    airflow scheduler &
    ```
   * Access UI at `localhost:8080`. Turn on the `realtime_ingestion_pipeline` to start pulling API data every 5 minutes.

## Design Trade-offs & Decisions
1. **Lambda / Micro-Batch Architecture**: We modeled a realistic "Lambda" style architecture. Daily batch jobs process large historical data, while Airflow's 5-minute micro-batch DAG polls the FastAPI endpoint to capture real-time application events without the immense overhead of Kafka/Flink for standard BI.
2. **Standard Airflow Operators**: We opted to use standard SQL execution and external platform orchestration rather than maintaining complex Python ingestion logic. This abstracts away the load mechanism and leverages the warehouse computing power.
3. **dbt for Data Quality Tests**: Custom testing frameworks are prone to bugs and high maintenance. Standardizing on dbt constraints keeps our code D.R.Y and leverages community best practices.

## Analytics & BI Impact
The queries found in `analytics/queries.sql` power the primary KPIs requested by the business:
- **Daily Active Users**
- **Conversion Funnel Rate** (View -> Cart -> Checkout -> Purchase)
- **Revenue Trends**
