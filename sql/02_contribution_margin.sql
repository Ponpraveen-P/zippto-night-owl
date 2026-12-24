-- ============================================================================
-- Zippto Night Owl: Step 2 - Auditable Contribution Margin & Unit Economics (M2)
-- Cost Sheet Parameters (from data/raw/cost_sheet.json & cost_rider_by_hour.csv):
--   gross_margin_on_goods = 0.22
--   packaging_cost_per_order = 7.0 INR
--   night_store_cost_per_store_per_night_inr = 2300.0 INR (16 night-enabled stores x 56 nights = 896 store-nights)
--   Primary Net Revenue (refund-adjusted Net GMV basis): 0.22 * (net_gmv - discount) + delivery_fee
--   Sensitivity 1 (Literal gross delivered GMV basis):    0.22 * (gmv - discount) + delivery_fee
--   Sensitivity 2 (Full refund write-off basis):          0.22 * (gmv - discount) + delivery_fee - refund_amount
-- ============================================================================

-- 1. Order-level unit economics enrichment view/table
CREATE OR REPLACE TABLE order_unit_economics AS
SELECT
    o.*,
    COALESCE(sn.allocated_cost_per_order, 0.0) AS night_store_cost_allocated,
    (0.22 * (o.net_gmv - o.discount) + o.delivery_fee) AS net_revenue,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) AS net_revenue_gross_basis,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee - o.refund_amount) AS net_revenue_full_refund_basis,
    (o.rider_cost_per_order + o.packaging_cost) AS variable_cost,
    (o.rider_cost_per_order + o.packaging_cost + COALESCE(sn.allocated_cost_per_order, 0.0)) AS total_cost,
    -- Variable Contribution Margin (before fixed night store overhead)
    ((0.22 * (o.net_gmv - o.discount) + o.delivery_fee) - (o.rider_cost_per_order + o.packaging_cost)) AS variable_cm,
    -- Full Contribution Margin (Primary: Net-GMV basis)
    ((0.22 * (o.net_gmv - o.discount) + o.delivery_fee) - (o.rider_cost_per_order + o.packaging_cost + COALESCE(sn.allocated_cost_per_order, 0.0))) AS contribution_margin,
    -- Full Contribution Margin Sensitivity 1 (Gross-GMV basis)
    ((0.22 * (o.gmv - o.discount) + o.delivery_fee) - (o.rider_cost_per_order + o.packaging_cost + COALESCE(sn.allocated_cost_per_order, 0.0))) AS contribution_margin_gross_basis,
    -- Full Contribution Margin Sensitivity 2 (Full refund write-off basis)
    ((0.22 * (o.gmv - o.discount) + o.delivery_fee - o.refund_amount) - (o.rider_cost_per_order + o.packaging_cost + COALESCE(sn.allocated_cost_per_order, 0.0))) AS contribution_margin_full_refund_basis
FROM clean_delivered_orders o
LEFT JOIN store_nights_calendar sn
    ON o.store_id = sn.store_id
   AND o.order_date_ist = sn.order_date_ist
   AND o.since_launch
   AND o.is_night;

-- 2. Post-launch Night vs Day Summary (includes full store_nights_calendar fixed costs)
CREATE OR REPLACE VIEW v_ue_night_vs_day AS
WITH fixed_night AS (
    SELECT
        'Night' AS day_night,
        COUNT(*) AS store_nights,
        SUM(store_night_fixed_cost) AS fixed_store_cost_total
    FROM store_nights_calendar
),
order_agg AS (
    SELECT
        day_night,
        COUNT(*) AS delivered_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunds,
        SUM(net_gmv) AS net_gmv,
        SUM(discount) AS discounts,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_costs,
        SUM(packaging_cost) AS packaging_costs,
        SUM(variable_cm) AS variable_cm_total,
        SUM(net_revenue_gross_basis) AS net_revenue_gross_total,
        SUM(net_revenue_full_refund_basis) AS net_revenue_full_refund_total
    FROM order_unit_economics
    WHERE since_launch
    GROUP BY day_night
)
SELECT
    o.day_night,
    o.delivered_orders,
    COALESCE(f.store_nights, 0) AS store_nights,
    o.gross_gmv,
    o.refunds,
    o.net_gmv,
    o.discounts,
    o.delivery_fees,
    o.net_revenue,
    o.rider_costs,
    o.packaging_costs,
    COALESCE(f.fixed_store_cost_total, 0.0) AS store_costs,
    o.variable_cm_total,
    (o.variable_cm_total - COALESCE(f.fixed_store_cost_total, 0.0)) AS cm_total,
    (o.net_revenue / o.delivered_orders) AS net_revenue_per_order,
    (o.rider_costs / o.delivered_orders) AS rider_cost_per_order,
    (o.packaging_costs / o.delivered_orders) AS packaging_cost_per_order,
    (COALESCE(f.fixed_store_cost_total, 0.0) / o.delivered_orders) AS store_cost_per_order,
    (o.variable_cm_total / o.delivered_orders) AS variable_cm_per_order,
    ((o.variable_cm_total - COALESCE(f.fixed_store_cost_total, 0.0)) / o.delivered_orders) AS cm_per_order,
    ((o.net_revenue_gross_total - o.rider_costs - o.packaging_costs - COALESCE(f.fixed_store_cost_total, 0.0)) / o.delivered_orders) AS cm_gross_basis_per_order,
    ((o.net_revenue_full_refund_total - o.rider_costs - o.packaging_costs - COALESCE(f.fixed_store_cost_total, 0.0)) / o.delivered_orders) AS cm_full_refund_per_order
FROM order_agg o
LEFT JOIN fixed_night f ON o.day_night = f.day_night
ORDER BY o.day_night DESC;

-- 3. Post-launch City-wise Night Unit Economics (calendar-anchored fixed store cost)
CREATE OR REPLACE VIEW v_ue_city_night AS
WITH fixed_city AS (
    SELECT
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(store_night_fixed_cost) AS fixed_store_cost_total
    FROM store_nights_calendar
    GROUP BY city
),
order_city AS (
    SELECT
        city,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunds,
        SUM(net_gmv) AS net_gmv,
        SUM(discount) AS discounts,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_costs,
        SUM(packaging_cost) AS packaging_costs,
        SUM(variable_cm) AS variable_cm_total,
        SUM(contribution_margin_gross_basis) AS cm_gross_basis_total,
        SUM(contribution_margin_full_refund_basis) AS cm_full_refund_total
    FROM order_unit_economics
    WHERE since_launch AND is_night
    GROUP BY city
)
SELECT
    f.city,
    COALESCE(o.night_orders, 0) AS night_orders,
    f.store_nights,
    f.zero_order_store_nights,
    (COALESCE(o.night_orders, 0) * 1.0 / f.store_nights) AS orders_per_store_night,
    (o.gross_gmv / o.night_orders) AS aov_gmv,
    o.net_gmv,
    o.net_revenue,
    o.rider_costs,
    o.packaging_costs,
    f.fixed_store_cost_total AS store_costs,
    (o.variable_cm_total / o.night_orders) AS variable_cm_per_order,
    (f.fixed_store_cost_total / o.night_orders) AS store_cost_per_order,
    ((o.variable_cm_total - f.fixed_store_cost_total) / o.night_orders) AS cm_per_order,
    (o.variable_cm_total - f.fixed_store_cost_total) AS cm_total,
    (o.cm_gross_basis_total / o.night_orders) AS cm_gross_basis_per_order,
    (o.cm_full_refund_total / o.night_orders) AS cm_full_refund_per_order,
    (2300.0 / (o.variable_cm_total / o.night_orders)) AS breakeven_orders_per_store_night
FROM fixed_city f
LEFT JOIN order_city o ON f.city = o.city
ORDER BY cm_per_order ASC;

-- 4. Post-launch Store-wise Night Unit Economics (includes all 16 night-enabled stores)
CREATE OR REPLACE VIEW v_ue_store_night AS
WITH fixed_store AS (
    SELECT
        store_id,
        city,
        COUNT(*) AS store_nights,
        SUM(CASE WHEN night_orders = 0 THEN 1 ELSE 0 END) AS zero_order_store_nights,
        SUM(store_night_fixed_cost) AS fixed_store_cost_total
    FROM store_nights_calendar
    GROUP BY store_id, city
),
order_store AS (
    SELECT
        store_id,
        COUNT(*) AS night_orders,
        SUM(net_gmv) AS net_gmv,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_costs,
        SUM(packaging_cost) AS packaging_costs,
        SUM(variable_cm) AS variable_cm_total
    FROM order_unit_economics
    WHERE since_launch AND is_night
    GROUP BY store_id
)
SELECT
    f.store_id,
    f.city,
    COALESCE(o.night_orders, 0) AS night_orders,
    f.store_nights,
    (COALESCE(o.night_orders, 0) * 1.0 / f.store_nights) AS orders_per_store_night,
    o.net_gmv,
    f.fixed_store_cost_total AS store_costs,
    (o.variable_cm_total / o.night_orders) AS variable_cm_per_order,
    (f.fixed_store_cost_total / o.night_orders) AS store_cost_per_order,
    ((o.variable_cm_total - f.fixed_store_cost_total) / o.night_orders) AS cm_per_order,
    (o.variable_cm_total - f.fixed_store_cost_total) AS cm_total
FROM fixed_store f
LEFT JOIN order_store o ON f.store_id = o.store_id
ORDER BY cm_per_order ASC;

-- 5. Post-launch Hourly Unit Economics (0-23 IST)
CREATE OR REPLACE VIEW v_ue_hourly AS
SELECT
    hour_ist,
    hour_band,
    day_night,
    COUNT(*) AS orders,
    SUM(net_gmv) AS net_gmv,
    AVG(gmv) AS aov_gmv,
    AVG(net_revenue) AS net_revenue_per_order,
    AVG(rider_cost_per_order) AS rider_cost_per_order,
    AVG(packaging_cost) AS packaging_cost_per_order,
    AVG(night_store_cost_allocated) AS store_cost_per_order,
    AVG(variable_cm) AS variable_cm_per_order,
    AVG(contribution_margin) AS cm_per_order,
    SUM(contribution_margin) AS cm_total
FROM order_unit_economics
WHERE since_launch
GROUP BY hour_ist, hour_band, day_night
ORDER BY hour_ist;

-- 6. Weekly Unit Economics across all 16 weeks (Night vs Day)
CREATE OR REPLACE VIEW v_ue_weekly AS
WITH fixed_week AS (
    SELECT
        week_number,
        'Night' AS day_night,
        SUM(store_night_fixed_cost) AS fixed_store_cost_total
    FROM store_nights_calendar
    GROUP BY week_number
),
order_week AS (
    SELECT
        week_number,
        day_night,
        COUNT(*) AS orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunds,
        SUM(net_gmv) AS net_gmv,
        SUM(variable_cm) AS variable_cm_total
    FROM order_unit_economics
    GROUP BY week_number, day_night
)
SELECT
    o.week_number,
    o.day_night,
    o.orders,
    o.gross_gmv,
    o.refunds,
    o.net_gmv,
    COALESCE(f.fixed_store_cost_total, 0.0) AS store_costs,
    (o.variable_cm_total / o.orders) AS variable_cm_per_order,
    ((o.variable_cm_total - COALESCE(f.fixed_store_cost_total, 0.0)) / o.orders) AS cm_per_order,
    (o.variable_cm_total - COALESCE(f.fixed_store_cost_total, 0.0)) AS cm_total
FROM order_week o
LEFT JOIN fixed_week f ON o.week_number = f.week_number AND o.day_night = f.day_night
ORDER BY o.week_number, o.day_night DESC;
