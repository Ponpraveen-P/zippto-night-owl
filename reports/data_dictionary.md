# Zippto Night Owl — Data Dictionary (v1.1)

This data dictionary documents every column, key, data type, missingness profile, domain value, and analytical rule across all files in `data/raw/`.

---

## 1. `orders.csv` (340,249 raw rows × 15 columns)

Primary transactional event table containing order placements (`DELIVERED`, `CANCELLED`) and separate refund adjustment records (`REFUNDED`).

| Column | Raw Type | Target Clean Type | Nulls (Raw) | Unique (Raw) | Domain / Sample Values | Business Definition & Cleaning Notes |
|---|---|---|---:|---:|---|---|
| `order_id` | `str` | `VARCHAR` | 0 | 336,547 | `O0070731`, `O0013109-R`, `T0255645` | Order identifier. `O*` = real order; `O*-R` = refund row linked to parent `O*`; `T*` = QA test order. Not unique in raw data due to `3,702` duplicate rows. |
| `customer_id` | `str` | `VARCHAR` | 0 | 40,403 | `C000000`–`C041999`, `C_TEST_QA` | Foreign key to `customers.customer_id` and `experiment_assignment.customer_id`. `C_TEST_QA` appears on all `917` test rows (`is_test = True`). |
| `store_id` | `str` | `VARCHAR` | 0 | 28 | `SBEN00`–`SHYD06` | Foreign key to `stores.store_id`. 0 missing/orphan values. |
| `rider_id` | `str` | `VARCHAR` | 0 | 240 | `RBEN000`–`RHYD059` | Foreign key to `riders.rider_id`. 0 missing/orphan values. |
| `city` | `str` | `VARCHAR` | 0 | 13 | `Bengaluru`, `Bangalore`, `BLR`, `bengaluru `, `Mumbai`, `mumbai`, `Bombay`, `Gurugram`, `gurugram`, `Gurgaon`, `Hyderabad`, `hyderabad `, `Hyd` | City name at order capture. Contains `13` raw variants including `20,665` rows with trailing spaces. Normalized to 4 canonical cities: `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`. |
| `created_at` | `str` | `TIMESTAMP (IST)` | 0 | 333,070 | `2026-08-24T13:17:47Z` (`legacy_pos`), `2026-11-10 18:02:19` (`app`) | Order/refund event timestamp. **Mixed timezones:** `legacy_pos` (`102,224` rows) is UTC (`Z` suffix); `app` (`238,025` rows) is already IST. For `REFUNDED` rows, stamped exactly +6h after parent order; attribute refunds to parent `DELIVERED` order timestamp. |
| `source_system` | `str` | `VARCHAR` | 0 | 2 | `app` (238,025), `legacy_pos` (102,224) | Ingestion platform. Determines raw timezone convention (`legacy_pos` = UTC, `app` = IST). |
| `status` | `str` | `VARCHAR` | 0 | 3 | `DELIVERED` (321,328), `REFUNDED` (10,128), `CANCELLED` (8,793) | Lifecycle record type. Standard KPIs filter to `DELIVERED` orders; `REFUNDED` rows are aggregated onto parent `DELIVERED` orders via `REPLACE(order_id, '-R', '')`. |
| `gmv` | `float64` | `DECIMAL(10,2)` | 0 | 105,242 | `DELIVERED`: `[1.00, 4088.40]`; `REFUNDED`: `[-3166.67, -24.55]` | Gross Merchandise Value in INR (before discounts). Positive on `DELIVERED`/`CANCELLED` (`1.00` for test orders), negative on `REFUNDED` (20%–100% of parent order GMV). |
| `discount` | `float64` | `DECIMAL(10,2)` | 0 | 5,120 | `[0.00, 75.00]` | Promotional discount in INR (up to 15% of GMV, capped at ₹75). Always `0.00` on `REFUNDED` rows. |
| `delivery_fee` | `float64` | `DECIMAL(10,2)` | 0 | 3 | `0.0` (26,806), `15.0` (299,102), `25.0` (14,341) | Delivery fee charged to customer in INR. Day = `₹15`; Night `control` = `₹25`; Night `free_delivery` = `₹0`. Always `0.0` on `REFUNDED` rows. |
| `promo_code` | `str` | `VARCHAR` | 280,899 | 2 | `SAVE15` (53,726), `NIGHT15` (5,624), `NULL` (280,899) | Promo code applied (`SAVE15` on day orders, `NIGHT15` on night orders). `NULL` means no promo applied (not missing-data corruption). |
| `promised_minutes` | `int64` | `INTEGER` | 0 | 2 | `10` (307,854), `15` (32,395) | SLA delivery promise in minutes. |
| `delivered_minutes` | `float64` | `INTEGER` | 18,921 | 24 | `[4, 27]` (mean `9.44`) on `DELIVERED`; `NULL` on `CANCELLED`/`REFUNDED` | Actual delivery time in minutes. On-time defined as `delivered_minutes <= promised_minutes`. Nulls (`18,921`) correspond strictly to `CANCELLED` (`8,793`) + `REFUNDED` (`10,128`). |
| `is_test` | `bool` | `BOOLEAN` | 0 | 2 | `False` (339,332), `True` (917) | QA test order flag (`order_id LIKE 'T%'`, `customer_id = 'C_TEST_QA'`, `gmv = 1.0`). Excluded in data cleaning. |

---

## 2. `customers.csv` (42,000 rows × 3 columns)

| Column | Raw Type | Target Type | Nulls | Unique | Domain / Sample Values | Definition |
|---|---|---|---:|---:|---|---|
| `customer_id` | `str` | `VARCHAR` (PK) | 0 | 42,000 | `C000000`–`C041999` | Unique customer identifier (`1,598` customers have zero orders across the 16-week period). |
| `city` | `str` | `VARCHAR` | 0 | 4 | `Bengaluru` (14,374), `Mumbai` (12,641), `Gurugram` (7,527), `Hyderabad` (7,458) | Customer's registered city (already canonicalized). |
| `signup_date` | `str` | `DATE` | 0 | 400 | `2025-06-30` to `2026-08-03` | Date customer registered on Zippto (all pre-date the 16-week study window). |

---

## 3. `experiment_assignment.csv` (42,000 rows × 3 columns)

| Column | Raw Type | Target Type | Nulls | Unique | Domain / Sample Values | Definition |
|---|---|---|---:|---:|---|---|
| `customer_id` | `str` | `VARCHAR` (PK/FK) | 0 | 42,000 | `C000000`–`C041999` | 1:1 foreign key to `customers.customer_id`. Zero duplicates, zero missing assignments. |
| `experiment_group` | `str` | `VARCHAR` | 0 | 2 | `free_delivery` (21,098; 50.23%), `control` (20,902; 49.77%) | Randomized treatment arm for night delivery fee waiver (`₹0` vs `₹25`). |
| `assigned_at` | `str` | `DATE` | 0 | 1 | `2026-09-28` | Experiment launch date (`2026-09-28`, start of Week 9). Constant across all 42,000 users. |

---

## 4. `stores.csv` (28 rows × 3 columns)

| Column | Raw Type | Target Type | Nulls | Unique | Domain / Sample Values | Definition |
|---|---|---|---:|---:|---|---|
| `store_id` | `str` | `VARCHAR` (PK) | 0 | 28 | `SBEN00`–`SBEN06`, `SMUM00`–`SMUM06`, `SGUR00`–`SGUR06`, `SHYD00`–`SHYD06` | Unique dark-store ID (7 stores per city). |
| `city` | `str` | `VARCHAR` | 0 | 4 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | Canonical city of the store. |
| `night_enabled` | `bool` | `BOOLEAN` | 0 | 2 | `True` (16 stores: 4/city), `False` (12 stores: 3/city) | Whether the dark store operates during midnight–4 AM IST (`00:00–03:59`) since `2026-09-28`. |

---

## 5. `riders.csv` (240 rows × 2 columns)

| Column | Raw Type | Target Type | Nulls | Unique | Domain / Sample Values | Definition |
|---|---|---|---:|---:|---|---|
| `rider_id` | `str` | `VARCHAR` (PK) | 0 | 240 | `RBEN000`–`RBEN059`, `RMUM000`–`RMUM059`, `RGUR000`–`RGUR059`, `RHYD000`–`RHYD059` | Unique rider ID (60 riders per city). |
| `city` | `str` | `VARCHAR` | 0 | 4 | `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad` | Canonical city where rider operates. |

---

## 6. `cost_rider_by_hour.csv` (24 rows × 2 columns)

| Column | Raw Type | Target Type | Nulls | Unique | Domain / Values | Definition |
|---|---|---|---:|---:|---|---|
| `hour` | `int64` | `INTEGER` (PK) | 0 | 24 | `0`–`23` | Hour of day in **IST** (`0` = 00:00–00:59 IST, ..., `23` = 23:00–23:59 IST). |
| `rider_cost_per_order` | `float64` | `DECIMAL(10,2)` | 0 | 3 | `58.0` (hours 0–3), `42.0` (hours 4–5, 22–23), `34.0` (hours 6–21) | Per-order rider payout in INR based on order placement hour in IST. |

---

## 7. `cost_sheet.json` (4 keys)

| Key | Value | Definition & Accounting Rule |
|---|---|---|
| `gross_margin_on_goods` | `0.22` | Zippto earns 22% gross margin on discounted goods value (`0.22 * (GMV - discount)`). |
| `packaging_cost_per_order` | `7.0` | Variable packaging cost of ₹7.00 per delivered order. |
| `night_store_cost_per_store_per_night_inr` | `2300.0` | Fixed overhead of ₹2,300.00 per night-enabled store per night (00:00–04:00 IST) since `2026-09-28` (`16 stores × 56 nights = 896 store-nights = ₹2,060,800` total fixed night cost). |
| `notes` | `"Net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00-04:00 IST) since launch, spread over that store-night's orders."` | Exact formula basis. Note: Because refunds are separate negative GMV rows, we will evaluate and reconcile both literal gross-delivered net revenue and refund-adjusted net revenue in Unit Economics (`reports/unit_economics_report.md`). |
