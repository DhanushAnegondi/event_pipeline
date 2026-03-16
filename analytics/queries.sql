-- ==============================================================================
-- Analytics Queries
-- These queries answer the core business questions defined in the PRD.
-- They query the analytics layer (core dimension and fact tables) created by dbt.
-- ==============================================================================

USE DATABASE ANALYTICS_DB;
USE SCHEMA ANALYTICS_SCHEMA;

-- ------------------------------------------------------------------------------
-- 1. Daily Active Users (DAU)
-- Calculates the number of unique users who triggered any event per day.
-- ------------------------------------------------------------------------------
SELECT
    event_date AS reporting_date,
    COUNT(DISTINCT user_id) AS daily_active_users
FROM fact_events
GROUP BY 1
ORDER BY 1 DESC;

-- ------------------------------------------------------------------------------
-- 2. Conversion Funnel Rate (from View to Purchase)
-- Calculates the funnel drop-off for a given time period.
-- ------------------------------------------------------------------------------
WITH funnel AS (
    SELECT
        COUNT(DISTINCT CASE WHEN event_type = 'page_view' THEN session_id END) AS total_sessions,
        COUNT(DISTINCT CASE WHEN event_type = 'add_to_cart' THEN session_id END) AS cart_sessions,
        COUNT(DISTINCT CASE WHEN event_type = 'checkout' THEN session_id END) AS checkout_sessions,
        COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN session_id END) AS purchase_sessions
    FROM fact_events
    WHERE event_date >= DATEADD(DAY, -30, CURRENT_DATE())
)
SELECT
    total_sessions,
    cart_sessions,
    checkout_sessions,
    purchase_sessions,
    -- Conversion rates relative to total sessions
    ROUND(cart_sessions * 100.0 / NULLIF(total_sessions, 0), 2) AS view_to_cart_pct,
    ROUND(checkout_sessions * 100.0 / NULLIF(total_sessions, 0), 2) AS view_to_checkout_pct,
    ROUND(purchase_sessions * 100.0 / NULLIF(total_sessions, 0), 2) AS view_to_purchase_pct,
    -- Step-by-step conversion rates
    ROUND(purchase_sessions * 100.0 / NULLIF(checkout_sessions, 0), 2) AS checkout_to_purchase_pct
FROM funnel;

-- ------------------------------------------------------------------------------
-- 3. Revenue Trends Over Time
-- Uses the fact_orders and dim_date tables to show daily revenue.
-- ------------------------------------------------------------------------------
SELECT
    d.date_day AS reporting_date,
    COUNT(DISTINCT o.order_id) AS total_orders,
    SUM(o.total_amount) AS daily_revenue,
    SUM(o.quantity) AS total_items_sold
FROM dim_date d
LEFT JOIN fact_orders o
    ON d.date_day = o.order_date_day
WHERE d.date_day <= CURRENT_DATE()
  AND d.date_day >= DATEADD(DAY, -30, CURRENT_DATE())
GROUP BY 1
ORDER BY 1 DESC;
