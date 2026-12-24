-- ============================================================================
-- Zippto Night Owl: Step 3 - The 12 Mandatory Business Questions (DuckDB SQL)
-- Executed directly against cleaned tables and views in zippto.duckdb.
-- ============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
CREATE OR REPLACE VIEW v_q01 AS
SELECT
    COUNT(*)::BIGINT AS delivered_orders_clean
FROM clean_delivered_orders;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
CREATE OR REPLACE VIEW v_q02 AS
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC)::INTEGER AS city_rank,
    city,
    COUNT(*)::BIGINT AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM clean_delivered_orders
WHERE since_launch
GROUP BY city
ORDER BY city_rank;

-- Q3: What share of orders since launch are night orders (%)?
CREATE OR REPLACE VIEW v_q03 AS
SELECT
    COUNT(*) FILTER (WHERE is_night)::BIGINT AS night_orders,
    COUNT(*)::BIGINT AS total_post_launch_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct
FROM clean_delivered_orders
WHERE since_launch;

-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
CREATE OR REPLACE VIEW v_q04 AS
SELECT
    day_night,
    COUNT(*)::BIGINT AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv_inr,
    ROUND(AVG(net_gmv), 2) AS avg_net_gmv_inr
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;

-- Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
CREATE OR REPLACE VIEW v_q05 AS
SELECT
    day_night,
    COUNT(*) FILTER (WHERE is_on_time)::BIGINT AS on_time_orders,
    COUNT(*)::BIGINT AS total_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_pct
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- (Primary Net-GMV basis + Gross-GMV & Full-Refund sensitivity columns)
CREATE OR REPLACE VIEW v_q06 AS
SELECT
    day_night,
    delivered_orders,
    store_nights,
    ROUND(cm_per_order, 2) AS cm_per_order_inr,
    ROUND(cm_total, 2) AS cm_total_inr,
    ROUND(cm_gross_basis_per_order, 2) AS cm_gross_basis_per_order_inr,
    ROUND(cm_full_refund_per_order, 2) AS cm_full_refund_per_order_inr
FROM v_ue_night_vs_day
ORDER BY day_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
CREATE OR REPLACE VIEW v_q07 AS
SELECT
    city,
    night_orders,
    store_nights,
    ROUND(orders_per_store_night, 2) AS orders_per_store_night,
    ROUND(cm_per_order, 2) AS cm_per_night_order_inr,
    ROUND(cm_total, 2) AS cm_night_total_inr,
    ROUND(cm_gross_basis_per_order, 2) AS cm_gross_basis_per_order_inr
FROM v_ue_city_night
ORDER BY cm_per_order ASC;

-- Q8: Night repeat rate: of customers with at least one night order since launch, what % placed 2 or more?
CREATE OR REPLACE VIEW v_q08 AS
WITH customer_night_counts AS (
    SELECT
        customer_id,
        COUNT(*)::BIGINT AS night_order_count
    FROM clean_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*)::BIGINT AS night_customers_1plus,
    COUNT(*) FILTER (WHERE night_order_count >= 2)::BIGINT AS night_customers_2plus,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_order_count >= 2) / COUNT(*), 4) AS night_repeat_rate_pct
FROM customer_night_counts;

-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
CREATE OR REPLACE VIEW v_q09 AS
SELECT
    day_night,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_pct
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;

-- Q10: How many duplicate order rows did you remove?
CREATE OR REPLACE VIEW v_q10 AS
SELECT
    (SELECT COUNT(*) FROM raw_orders)::BIGINT AS raw_rows,
    (SELECT COUNT(*) FROM dedup_orders)::BIGINT AS rows_after_dedup,
    ((SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM dedup_orders))::BIGINT AS duplicate_rows_removed,
    (
        (SELECT COUNT(*) FROM raw_orders WHERE NOT is_test)
        - (SELECT COUNT(*) FROM clean_orders_all)
    )::BIGINT AS non_test_duplicate_rows_removed;

-- Q11: How many raw rows have timestamps stamped in UTC?
CREATE OR REPLACE VIEW v_q11 AS
SELECT
    COUNT(*) FILTER (WHERE source_system = 'legacy_pos')::BIGINT AS raw_utc_rows,
    COUNT(*) FILTER (WHERE source_system = 'app')::BIGINT AS raw_ist_rows,
    COUNT(*)::BIGINT AS total_raw_rows
FROM raw_orders;

-- Q12: Experiment: night orders per assigned user in free-delivery and control groups since launch, and % lift
CREATE OR REPLACE VIEW v_q12 AS
WITH user_night AS (
    SELECT
        e.experiment_group,
        e.customer_id,
        COALESCE(COUNT(o.order_id), 0)::BIGINT AS night_orders
    FROM dim_experiment e
    LEFT JOIN clean_delivered_orders o
        ON e.customer_id = o.customer_id
       AND o.since_launch
       AND o.is_night
    GROUP BY e.experiment_group, e.customer_id
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*)::BIGINT AS assigned_users,
        SUM(night_orders)::BIGINT AS total_night_orders,
        AVG(night_orders) AS night_orders_per_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    f.assigned_users AS free_delivery_users,
    f.total_night_orders AS free_delivery_night_orders,
    ROUND(f.night_orders_per_user, 6) AS free_delivery_orders_per_user,
    c.assigned_users AS control_users,
    c.total_night_orders AS control_night_orders,
    ROUND(c.night_orders_per_user, 6) AS control_orders_per_user,
    ROUND(f.night_orders_per_user - c.night_orders_per_user, 6) AS abs_lift_orders_per_user,
    ROUND(100.0 * (f.night_orders_per_user - c.night_orders_per_user) / c.night_orders_per_user, 4) AS pct_lift
FROM group_stats f
CROSS JOIN group_stats c
WHERE f.experiment_group = 'free_delivery'
  AND c.experiment_group = 'control';
