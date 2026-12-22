-- ============================================================================
-- Zippto Night Owl: Step 1 - Auditable SQL Data Cleaning Pipeline (DuckDB)
-- Preserves data/raw/ untouched and builds clean analytical tables.
-- ============================================================================

-- 1. Load raw tables cleanly
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv_auto('{{RAW_DIR}}/orders.csv', header = TRUE);

CREATE OR REPLACE TABLE dim_customers AS
SELECT
    customer_id,
    city,
    CAST(signup_date AS DATE) AS signup_date
FROM read_csv_auto('{{RAW_DIR}}/customers.csv', header = TRUE);

CREATE OR REPLACE TABLE dim_stores AS
SELECT
    store_id,
    city,
    CAST(night_enabled AS BOOLEAN) AS night_enabled
FROM read_csv_auto('{{RAW_DIR}}/stores.csv', header = TRUE);

CREATE OR REPLACE TABLE dim_riders AS
SELECT * FROM read_csv_auto('{{RAW_DIR}}/riders.csv', header = TRUE);

CREATE OR REPLACE TABLE dim_experiment AS
SELECT
    customer_id,
    experiment_group,
    CAST(assigned_at AS DATE) AS assigned_at
FROM read_csv_auto('{{RAW_DIR}}/experiment_assignment.csv', header = TRUE);

CREATE OR REPLACE TABLE cost_rider_by_hour AS
SELECT
    CAST(hour AS INTEGER) AS hour,
    CAST(rider_cost_per_order AS DOUBLE) AS rider_cost_per_order
FROM read_csv_auto('{{RAW_DIR}}/cost_rider_by_hour.csv', header = TRUE);

-- 2. Normalize city spellings, convert mixed UTC/IST timestamps to IST,
--    and deduplicate deterministically on (order_id, status)
CREATE OR REPLACE TABLE dedup_orders AS
WITH normalized AS (
    SELECT
        order_id,
        customer_id,
        store_id,
        rider_id,
        city AS city_raw,
        CASE LOWER(TRIM(city))
            WHEN 'bengaluru' THEN 'Bengaluru'
            WHEN 'bangalore' THEN 'Bengaluru'
            WHEN 'blr' THEN 'Bengaluru'
            WHEN 'mumbai' THEN 'Mumbai'
            WHEN 'bombay' THEN 'Mumbai'
            WHEN 'gurugram' THEN 'Gurugram'
            WHEN 'gurgaon' THEN 'Gurugram'
            WHEN 'hyderabad' THEN 'Hyderabad'
            WHEN 'hyd' THEN 'Hyderabad'
            ELSE NULL
        END AS city,
        created_at AS created_at_raw,
        source_system,
        CASE
            WHEN source_system = 'legacy_pos'
                THEN (CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata')
            WHEN source_system = 'app'
                THEN CAST(created_at AS TIMESTAMP)
            ELSE NULL
        END AS created_at_ist,
        status,
        CAST(gmv AS DOUBLE) AS gmv,
        CAST(discount AS DOUBLE) AS discount,
        CAST(delivery_fee AS DOUBLE) AS delivery_fee,
        promo_code,
        CAST(promised_minutes AS INTEGER) AS promised_minutes,
        CAST(delivered_minutes AS INTEGER) AS delivered_minutes,
        CAST(is_test AS BOOLEAN) AS is_test,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, status
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, city
        ) AS rn
    FROM raw_orders
)
SELECT * EXCLUDE (rn)
FROM normalized
WHERE rn = 1;

-- 3. Remove synthetic QA test orders (is_test = TRUE)
CREATE OR REPLACE TABLE clean_orders_all AS
SELECT *
FROM dedup_orders
WHERE NOT is_test;

-- 4. Separate CANCELLED and REFUNDED records
CREATE OR REPLACE TABLE clean_cancelled_orders AS
SELECT *
FROM clean_orders_all
WHERE status = 'CANCELLED';

CREATE OR REPLACE TABLE clean_refunds AS
SELECT
    *,
    REGEXP_REPLACE(order_id, '-R$', '') AS base_order_id
FROM clean_orders_all
WHERE status = 'REFUNDED';

-- 5. Build clean DELIVERED orders table enriched with linked refunds,
--    IST calendar attributes, Night/Day flag, SLA flag, store/experiment dims, and rider costs.
CREATE OR REPLACE TABLE clean_delivered_orders AS
WITH refund_agg AS (
    SELECT
        base_order_id AS order_id,
        SUM(gmv) AS refund_gmv_raw,
        -SUM(gmv) AS refund_amount,
        MAX(created_at_ist) AS refund_created_at_ist
    FROM clean_refunds
    GROUP BY base_order_id
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.city_raw,
    o.created_at_raw,
    o.created_at_ist,
    CAST(o.created_at_ist AS DATE) AS order_date_ist,
    EXTRACT(HOUR FROM o.created_at_ist)::INTEGER AS hour_ist,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night (00-04)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 4 AND 5 THEN 'Early Morning (04-06)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 6 AND 11 THEN 'Morning (06-12)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 12 AND 16 THEN 'Afternoon (12-17)'
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 17 AND 21 THEN 'Evening Peak (17-22)'
        ELSE 'Late Evening (22-24)'
    END AS hour_band,
    (EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3) AS is_night,
    CASE
        WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night'
        ELSE 'Day'
    END AS day_night,
    (o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch,
    (FLOOR(EPOCH(o.created_at_ist - TIMESTAMP '2026-08-03 00:00:00') / (7 * 86400))::INTEGER + 1) AS week_number,
    o.source_system,
    o.status,
    o.gmv,
    o.discount,
    o.delivery_fee,
    o.promo_code,
    o.promised_minutes,
    o.delivered_minutes,
    (o.delivered_minutes <= o.promised_minutes) AS is_on_time,
    COALESCE(r.refund_gmv_raw, 0.0) AS refund_gmv_raw,
    COALESCE(r.refund_amount, 0.0) AS refund_amount,
    (COALESCE(r.refund_amount, 0.0) > 0.0) AS is_refunded,
    (o.gmv - COALESCE(r.refund_amount, 0.0)) AS net_gmv,
    r.refund_created_at_ist,
    s.night_enabled,
    e.experiment_group,
    rc.rider_cost_per_order,
    7.0 AS packaging_cost
FROM clean_orders_all o
LEFT JOIN refund_agg r ON o.order_id = r.order_id
LEFT JOIN dim_stores s ON o.store_id = s.store_id
LEFT JOIN dim_experiment e ON o.customer_id = e.customer_id
LEFT JOIN cost_rider_by_hour rc ON EXTRACT(HOUR FROM o.created_at_ist)::INTEGER = rc.hour
WHERE o.status = 'DELIVERED';

-- 6. Build full Store-Night Calendar Spine (16 night-enabled stores x 56 nights = 896 store-nights)
CREATE OR REPLACE TABLE store_nights_calendar AS
WITH night_dates AS (
    SELECT CAST(UNNEST(GENERATE_SERIES(DATE '2026-09-28', DATE '2026-11-22', INTERVAL 1 DAY)) AS DATE) AS order_date_ist
),
night_orders_per_sn AS (
    SELECT
        store_id,
        order_date_ist,
        COUNT(*) AS night_orders
    FROM clean_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY store_id, order_date_ist
)
SELECT
    s.store_id,
    s.city,
    d.order_date_ist,
    (FLOOR(DATEDIFF('day', DATE '2026-09-28', d.order_date_ist) / 7)::INTEGER + 9) AS week_number,
    COALESCE(n.night_orders, 0) AS night_orders,
    2300.0 AS store_night_fixed_cost,
    CASE
        WHEN COALESCE(n.night_orders, 0) > 0 THEN 2300.0 / n.night_orders
        ELSE NULL
    END AS allocated_cost_per_order
FROM dim_stores s
CROSS JOIN night_dates d
LEFT JOIN night_orders_per_sn n
    ON s.store_id = n.store_id AND d.order_date_ist = n.order_date_ist
WHERE s.night_enabled;
