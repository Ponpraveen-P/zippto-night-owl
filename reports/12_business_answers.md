# Zippto Night Owl — 12 Mandatory Business Questions & SQL Validation (M3)

**Prepared:** 2026-12-24  
**Executable SQL Source:** [sql/03_twelve_business_questions.sql](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/sql/03_twelve_business_questions.sql)  
**Verification Suite:** [tests/test_unit_economics_and_questions.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/tests/test_unit_economics_and_questions.py)

Every answer below was executed directly in DuckDB (`data/processed/zippto.duckdb`) against cleaned analytical tables (`clean_delivered_orders`, `order_unit_economics`, `store_nights_calendar`, `dim_experiment`, `raw_orders`) and independently cross-verified against Pandas.

---

## Master Summary Table

| # | Business Question | Exact Answer | Unit | Methodology | SQL View |
|---|---|---|---|---|---|
| **Q1** | Delivered orders remaining after cleaning (all 16 weeks) | **316,981** | orders | Deduplicated on `(order_id, status)`, excluded `is_test = TRUE`, separated `CANCELLED` & `REFUNDED` | `v_q01` |
| **Q2** | Net GMV (GMV − refunds) by city since launch, ranked | **1. Bengaluru:** ₹32,123,771.74<br>**2. Mumbai:** ₹29,164,027.49<br>**3. Gurugram:** ₹17,017,372.66<br>**4. Hyderabad:** ₹16,815,852.52 | INR (₹) | `SUM(gmv - refund_amount)` for `since_launch = TRUE` (`created_at_ist >= 2026-09-28 00:00 IST`) | `v_q02` |
| **Q3** | Share of orders since launch that are night orders | **16.8904%** (`29,343 / 173,726`) | % | `100.0 * COUNT(hour_ist IN (0,1,2,3)) / COUNT(*)` post-launch | `v_q03` |
| **Q4** | Average GMV order value (AOV) for night and day orders since launch | **Night:** ₹475.08<br>**Day:** ₹575.30 | INR (₹) / order | `AVG(gmv)` on cleaned delivered orders post-launch | `v_q04` |
| **Q5** | On-time delivery % (`delivered_minutes <= promised_minutes`) since launch | **Night:** 80.3122% (`23,566 / 29,343`)<br>**Day:** 66.5840% (`96,136 / 144,383`) | % | `100.0 * AVG(delivered_minutes <= promised_minutes)` | `v_q05` |
| **Q6** | Contribution margin per order for night and day orders since launch | **Night:** -₹24.36 *(Gross: -₹21.52; Full Ref: -₹34.44)*<br>**Day:** +₹94.88 *(Gross: +₹97.17; Full Ref: +₹86.76)* | INR (₹) / order | Primary: `0.22*(Net GMV - Disc) + Delivery Fee - Rider - Packaging - Store Cost` (`896 × ₹2,300` spine) | `v_q06` |
| **Q7** | City with most negative contribution margin per night order | **Hyderabad** (`-₹54.67` / night order) | City & INR | Ranked `v_ue_city_night` ascending (`Hyderabad -₹54.67`, `Gurugram -₹53.49`, `Mumbai -₹12.34`, `Bengaluru -₹4.69`) | `v_q07` |
| **Q8** | Night repeat rate (≥2 night orders among ≥1 night-order customers since launch) | **85.7159%** (`7,687 / 8,968`) | % | Customer-level count of post-launch night delivered orders (`>= 2` / `>= 1`) | `v_q08` |
| **Q9** | Refund rate (refunded GMV as % of GMV) since launch | **Night:** 2.7188% (`₹378,998.28 / ₹13,940,154.26`)<br>**Day:** 1.8104% (`₹1,503,782.75 / ₹83,063,651.18`) | % | Refunds linked via `base_order_id` (`-R` stripped) to parent delivered order | `v_q09` |
| **Q10** | Duplicate order rows removed | **3,702** *(3,685 non-test + 17 test)* | rows | `COUNT(raw_orders) - COUNT(dedup_orders)` on `(order_id, status)` after city & IST normalization | `v_q10` |
| **Q11** | Raw rows with timestamps stamped in UTC | **102,224** (`30.04%` of `340,249`) | rows | `source_system = 'legacy_pos'` (100% match with trailing `'Z'` timestamps) | `v_q11` |
| **Q12** | Experiment: night orders per assigned user (`free_delivery` vs `control`) & % lift | **Free Delivery:** `0.746706` (`15,754 / 21,098`)<br>**Control:** `0.650129` (`13,589 / 20,902`)<br>**Lift:** **+14.8550%** (`+0.096577`) | orders/user & % | Intention-to-Treat across all `42,000` assigned users in `dim_experiment` | `v_q12` |

---

## Detailed Question-by-Question SQL, Validation & Explanations

### Q1. How many delivered orders remain after cleaning across all 16 weeks?
- **Answer:** **316,981 delivered orders**
- **Calculation:** From `340,249` raw rows, removed `3,702` duplicate `(order_id, status)` rows (`336,547` remaining), excluded `900` unique test rows (`335,647` remaining), separated `8,661` `CANCELLED` orders and `10,005` `REFUNDED` adjustment rows (`-R`), leaving `316,981` clean `DELIVERED` orders across Weeks 1–16.
```sql
SELECT COUNT(*)::BIGINT AS delivered_orders_clean
FROM clean_delivered_orders;
```

### Q2. Net GMV (GMV minus refunds) by city since launch, ranked.
- **Answer:**
  1. **Bengaluru:** ₹32,123,771.74 (`58,749` orders; Gross ₹32,768,928.70 − Refunds ₹645,156.96)
  2. **Mumbai:** ₹29,164,027.49 (`53,326` orders; Gross ₹29,750,190.00 − Refunds ₹586,162.51)
  3. **Gurugram:** ₹17,017,372.66 (`31,009` orders; Gross ₹17,351,666.92 − Refunds ₹334,294.26)
  4. **Hyderabad:** ₹16,815,852.52 (`30,642` orders; Gross ₹17,133,019.82 − Refunds ₹317,167.30)
  *(Total post-launch Net GMV across all 4 cities = ₹95,121,024.41)*
- **Calculation:** Filtered to `since_launch` (`created_at_ist >= '2026-09-28 00:00:00'`), with refunds linked to parent `DELIVERED` orders via `base_order_id`.
```sql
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
```

### Q3. Percentage of orders since launch that are night orders.
- **Answer:** **16.8904%** (`29,343` night orders out of `173,726` total post-launch delivered orders)
- **Calculation:** `hour_ist IN (0, 1, 2, 3)` divided by all post-launch delivered orders (`29,343 / 173,726 = 16.8904%`).
```sql
SELECT
    COUNT(*) FILTER (WHERE is_night)::BIGINT AS night_orders,
    COUNT(*)::BIGINT AS total_post_launch_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 4) AS night_order_share_pct
FROM clean_delivered_orders
WHERE since_launch;
```

### Q4. Average GMV order value for night and day orders since launch.
- **Answer:** **Night:** **₹475.08** (`₹462.16` Net GMV) | **Day:** **₹575.30** (`₹564.89` Net GMV)
- **Calculation:** Arithmetic mean of delivered `gmv` (`SUM(gmv) / COUNT(*)`) post-launch (`₹13,940,154.26 / 29,343 = ₹475.08`; `₹83,063,651.18 / 144,383 = ₹575.30`). Night baskets average ₹100.22 smaller than Day baskets.
```sql
SELECT
    day_night,
    COUNT(*)::BIGINT AS orders,
    ROUND(AVG(gmv), 2) AS avg_gmv_inr,
    ROUND(AVG(net_gmv), 2) AS avg_net_gmv_inr
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
```

### Q5. On-time delivery percentage for night and day orders since launch.
- **Answer:** **Night:** **80.3122%** (`23,566 / 29,343`) | **Day:** **66.5840%** (`96,136 / 144,383`)
- **Calculation:** Defined as `delivered_minutes <= promised_minutes` ("delivered within the promised minutes"). Lower night traffic improves night SLA attainment by +13.73 percentage points over daytime.
```sql
SELECT
    day_night,
    COUNT(*) FILTER (WHERE is_on_time)::BIGINT AS on_time_orders,
    COUNT(*)::BIGINT AS total_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_on_time) / COUNT(*), 4) AS on_time_pct
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
```

### Q6. Contribution margin per order for night and day orders since launch.
- **Answer (Primary Net-GMV Basis):** **Night:** **-₹24.36/order** (`-₹714,893.05` total) | **Day:** **+₹94.88/order** (`+₹13,699,481.55` total)
- **Sensitivity Reconciliation:** Literal Gross-GMV basis (`0.22*(GMV - Discount) + Fee`): Night **-₹21.52**, Day **+₹97.17**; Full Refund Write-Off basis: Night **-₹34.44**, Day **+₹86.76**.
- **Calculation:** Uses `store_nights_calendar` (`16 night-enabled stores × 56 nights = 896 store-nights × ₹2,300 = ₹2,060,800`) so zero-order store-nights are never omitted.
```sql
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
```

### Q7. Which city has the most negative contribution margin per night order?
- **Answer:** **Hyderabad** (**-₹54.67 per night order**; `-₹276,700.42` total across `5,061` orders, `22.59` orders/store-night)
  - Full ranking (worst to best): **1. Hyderabad** (`-₹54.67`), **2. Gurugram** (`-₹53.49`), **3. Mumbai** (`-₹12.34`), **4. Bengaluru** (`-₹4.69`). *(Same ranking under Gross-GMV basis: Hyderabad `-₹52.14` vs Gurugram `-₹50.65`.)*
```sql
SELECT
    city,
    night_orders,
    store_nights,
    ROUND(orders_per_store_night, 2) AS orders_per_store_night,
    ROUND(cm_per_order, 2) AS cm_per_night_order_inr,
    ROUND(cm_total, 2) AS cm_night_total_inr
FROM v_ue_city_night
ORDER BY cm_per_order ASC;
```

### Q8. Night repeat rate: among customers with ≥1 night order since launch, what % placed ≥2 night orders?
- **Answer:** **85.7159%** (`7,687` repeat customers out of `8,968` distinct night customers)
- **Calculation:** Counts distinct cleaned night delivered orders per `customer_id` since `2026-09-28 00:00 IST`.
```sql
WITH customer_night_counts AS (
    SELECT customer_id, COUNT(*)::BIGINT AS night_order_count
    FROM clean_delivered_orders
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*)::BIGINT AS night_customers_1plus,
    COUNT(*) FILTER (WHERE night_order_count >= 2)::BIGINT AS night_customers_2plus,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_order_count >= 2) / COUNT(*), 4) AS night_repeat_rate_pct
FROM customer_night_counts;
```

### Q9. Refund rate (refunded GMV as % of GMV) for night and day orders since launch.
- **Answer:** **Night:** **2.7188%** (`₹378,998.28 / ₹13,940,154.26`) | **Day:** **1.8104%** (`₹1,503,782.75 / ₹83,063,651.18`)
- **Calculation:** Refunds (`-R` rows) are linked back to their parent `DELIVERED` order so `+6h` refund timestamps never leak across the Night/Day or Launch boundaries. Night refund rate is **1.50×** higher than Day (`+0.91 pp`).
```sql
SELECT
    day_night,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 4) AS refund_rate_pct
FROM clean_delivered_orders
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC;
```

### Q10. Number of duplicate order rows removed.
- **Answer:** **3,702 duplicate rows removed** (`340,249` raw → `336,547` after deduplication on `(order_id, status)` after city and IST normalization).
- **Note:** `17` of those `3,702` duplicates occur inside `is_test = TRUE` rows (`3,685` duplicates are among non-test rows). Regardless of whether test removal occurs before or after deduplication, the exact same `335,647` clean non-test records and `316,981` delivered orders remain.
```sql
SELECT
    (SELECT COUNT(*) FROM raw_orders)::BIGINT AS raw_rows,
    (SELECT COUNT(*) FROM dedup_orders)::BIGINT AS rows_after_dedup,
    ((SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM dedup_orders))::BIGINT AS duplicate_rows_removed,
    ((SELECT COUNT(*) FROM raw_orders WHERE NOT is_test) - (SELECT COUNT(*) FROM clean_orders_all))::BIGINT AS non_test_duplicate_rows_removed;
```

### Q11. Number of raw rows with timestamps stamped in UTC.
- **Answer:** **102,224 raw rows** (`30.04%` of `340,249` raw rows; remaining `238,025` rows are `app` IST rows).
- **Verification:** `source_system = 'legacy_pos'` matches trailing `'Z'` timestamps 1-for-1 (`102,224 == 102,224`).
```sql
SELECT
    COUNT(*) FILTER (WHERE source_system = 'legacy_pos')::BIGINT AS raw_utc_rows,
    COUNT(*) FILTER (WHERE source_system = 'app')::BIGINT AS raw_ist_rows,
    COUNT(*)::BIGINT AS total_raw_rows
FROM raw_orders;
```

### Q12. Experiment: night orders per assigned user in free-delivery and control groups since launch, and % lift.
- **Answer:**
  - **`free_delivery` group:** **0.746706** night orders/user (`15,754` night orders across `21,098` assigned users)
  - **`control` group:** **0.650129** night orders/user (`13,589` night orders across `20,902` assigned users)
  - **Absolute Lift:** **+0.096577** night orders/user
  - **Percentage Lift:** **+14.8550%**
- **Calculation:** Intention-to-Treat (ITT) across all `42,000` randomized users in `experiment_assignment.csv` (`LEFT JOIN` onto post-launch delivered night orders so non-ordering assigned users contribute `0` orders rather than being dropped).
```sql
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
```
