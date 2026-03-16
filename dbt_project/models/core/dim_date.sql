WITH generate_date AS (
    -- Snowflake trick: Generate dates from 2025-01-01 to 2030-01-01
    SELECT DATEADD(DAY, SEQ4(), '2025-01-01'::DATE) AS date_day
    FROM TABLE(GENERATOR(ROWCOUNT => 1826)) -- 5 years
)

SELECT
    date_day,
    EXTRACT(YEAR FROM date_day) AS year,
    EXTRACT(MONTH FROM date_day) AS month,
    EXTRACT(DAY FROM date_day) AS day,
    EXTRACT(DAYOFWEEK FROM date_day) AS day_of_week,
    EXTRACT(QUARTER FROM date_day) AS quarter
FROM generate_date
