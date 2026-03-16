-- ============================================================================
-- Snowflake Infrastructure Setup for Analytics Data Platform
-- Goal: Create raw layers, stages, and file formats for ingestion.
-- ============================================================================

-- 1. Create Database and Schemas
CREATE DATABASE IF NOT EXISTS ANALYTICS_DB;
USE DATABASE ANALYTICS_DB;

CREATE SCHEMA IF NOT EXISTS RAW_SCHEMA;
CREATE SCHEMA IF NOT EXISTS STAGING_SCHEMA;
CREATE SCHEMA IF NOT EXISTS ANALYTICS_SCHEMA;

-- 2. Create File Formats
CREATE OR REPLACE FILE FORMAT RAW_SCHEMA.JSON_FORMAT
TYPE = 'JSON'
STRIP_OUTER_ARRAY = TRUE
IGNORE_UTF8_ERRORS = TRUE;

CREATE OR REPLACE FILE FORMAT RAW_SCHEMA.CSV_FORMAT
TYPE = 'CSV'
FIELD_DELIMITER = ','
SKIP_HEADER = 1
FIELD_OPTIONALLY_ENCLOSED_BY = '"'
NULL_IF = ('NULL', 'null', '')
EMPTY_FIELD_AS_NULL = TRUE;

-- 3. Create External Stage (Points to AWS S3 wrapper)
-- Replace with actual AWS credentials and S3 bucket in production
CREATE OR REPLACE STAGE RAW_SCHEMA.S3_RAW_STAGE
    URL = 's3://analytics-data-platform-raw-zone-bucket/';
    -- CREDENTIALS = (AWS_KEY_ID = '****' AWS_SECRET_KEY = '****')
    -- To mock this locally with Snowflake, you can use PUT commands or
    -- Internal Stages, but S3 connection is standard.

-- 4. Create Landing / Raw Tables
-- Raw Events (JSON is stored natively in a variant column)
CREATE OR REPLACE TABLE RAW_SCHEMA.RAW_EVENTS (
    RAW_DATA VARIANT,
    FILE_NAME STRING,
    LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Raw Transactions (CSV columns mapped directly)
CREATE OR REPLACE TABLE RAW_SCHEMA.RAW_ORDERS (
    ORDER_ID VARCHAR,
    USER_ID VARCHAR,
    PRODUCT_ID VARCHAR,
    QUANTITY NUMBER,
    TOTAL_AMOUNT FLOAT,
    ORDER_DATE TIMESTAMP_NTZ,
    STATUS VARCHAR,
    FILE_NAME STRING,
    LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Raw Users (Dimensional Snapshot)
CREATE OR REPLACE TABLE RAW_SCHEMA.RAW_USERS (
    USER_ID VARCHAR,
    FIRST_NAME VARCHAR,
    LAST_NAME VARCHAR,
    EMAIL VARCHAR,
    SIGNUP_DATE DATE,
    FILE_NAME STRING,
    LOADED_AT TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);
