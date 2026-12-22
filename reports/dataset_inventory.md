# Zippto Night Owl — Dataset Inventory (v1.1)

**Source Archive:** `1797833337810-zippto_night_owl_v1.1_(1).zip`  
**Raw Extraction Directory:** `data/raw/` (read-only preserved copies; never modified in-place)  
**Inspection Date:** 2026-12-21  

---

## 1. File Inventory Summary

| # | Filename | Type | Size (Bytes) | Rows | Columns | Role in Analytical Model | Primary Key Candidate |
|---|---|---|---:|---:|---:|---|---|
| 1 | `orders.csv` | CSV | 36,922,116 | 340,249 | 15 | Fact table (order transactions, cancellations, and negative refund rows) | Composite `(order_id, status)` after deduplication & cleaning |
| 2 | `customers.csv` | CSV | 1,172,579 | 42,000 | 3 | Customer dimension (home city, signup date) | `customer_id` |
| 3 | `experiment_assignment.csv` | CSV | 1,260,629 | 42,000 | 3 | Randomized A/B assignment (`free_delivery` vs `control`) | `customer_id` (1:1 with `customers.csv`) |
| 4 | `stores.csv` | CSV | 628 | 28 | 3 | Dark-store dimension (4 cities × 7 stores; 16 night-enabled) | `store_id` |
| 5 | `riders.csv` | CSV | 4,094 | 240 | 2 | Delivery rider dimension (4 cities × 60 riders) | `rider_id` |
| 6 | `cost_rider_by_hour.csv` | CSV | 208 | 24 | 2 | Hourly rider payout lookup table (hours 0–23 IST) | `hour` |
| 7 | `cost_sheet.json` | JSON | 324 | — | 4 keys | Unit economics parameters & accounting notes | Config object |
| 8 | `questions.md` | Markdown | 1,811 | — | — | Official business definitions & 12 mandatory questions | Documentation |
| 9 | `README.md` | Markdown | 810 | — | — | Dataset v1.1 release notes and high-level schema overview | Documentation |

---

## 2. Structural & Time-Span Overview

- **Coverage Period (IST):** 16 full weeks from Monday `2026-08-03 06:00:31 IST` through Sunday `2026-11-22 23:59:33 IST` for delivered orders (with 36 refund rows stamped `+6h` into early morning `2026-11-23` IST, max `2026-11-23 05:03:47 IST`, corresponding to late-evening `2026-11-22` parent orders).
- **Pre-Launch Window (Weeks 1–8):** `2026-08-03 00:00:00 IST` to `2026-09-27 23:59:59 IST`. Operating hours in cleaned data are strictly `06:00–23:59 IST` (0 night orders).
- **Post-Launch Window ("Since Launch", Weeks 9–16):** `2026-09-28 00:00:00 IST` to `2026-11-22 23:59:59 IST` (56 calendar nights). Night orders occur exclusively in hours `00:00–03:59 IST` (`hour_ist IN {0, 1, 2, 3}`) across the 16 `night_enabled = True` stores (`4` per city).
- **Cities Covered (4 canonical cities):** `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`.

---

## 3. Foreign-Key & Referential Integrity Profile

| Relationship | Check Result (Raw) | Notes |
|---|---|---|
| `customers.customer_id` ↔ `experiment_assignment.customer_id` | Exact 1:1 match (`42,000` vs `42,000`) | 0 missing, 0 extra, 0 duplicates in either table (`free_delivery`: `21,098`; `control`: `20,902`). |
| `orders.customer_id` → `customers.customer_id` | `917` orphan rows (all `C_TEST_QA`) | Every orphan row has `is_test = True` and `order_id` starting with `T`. After removing test orders, 0 orphans remain. Note: `1,598` real customers placed 0 raw orders. |
| `orders.store_id` → `stores.store_id` | `0` orphan rows (`28` stores matched) | All 28 stores appear in `orders.csv`. |
| `orders.rider_id` → `riders.rider_id` | `0` orphan rows (`240` riders matched) | All 240 riders appear in `orders.csv`. |
| `orders` (REFUNDED `order_id` minus `-R`) → `orders` (DELIVERED `order_id`) | `10,128` of `10,128` matched (`0` unlinked) | All refund rows end in `-R` and link 100% to a parent `DELIVERED` order (with matching `customer_id`, `store_id`, and canonical `city`). |
| `orders.city` (canonicalized) vs `stores.city`, `riders.city`, `customers.city` | `0` cross-city mismatches | After mapping the 13 raw city variants to 4 canonical names, order city matches store, rider, and customer city on 100% of non-test rows. |

---

## 4. Initial Data-Quality Issues Observed (Raw Counts Before Deduplication)

| Issue ID | Observed Anomaly | Raw Scope / Magnitude | Verification Basis |
|---|---|---|---|
| **DQ-A** | Duplicate order records | `3,702` duplicate rows (`7,404` rows across `3,702` `(order_id, status)` pairs): `1,133` exact row-for-row duplicates + `2,569` cross-system/spelling-variant duplicates (`app` vs `legacy_pos` and/or city spelling differences). Breakdown by status/test: `3,461` real DELIVERED, `16` test DELIVERED, `123` REFUNDED, `101` real CANCELLED, `1` test CANCELLED. | Canonicalizing `city` and converting `created_at` to IST reduces all `3,702` duplicate pairs to `0` value conflicts. |
| **DQ-B** | Inconsistent city spellings & trailing spaces | `13` distinct raw values for 4 cities in `orders.csv`, including `20,665` rows with trailing whitespace (`'bengaluru '` `11,624`; `'hyderabad '` `9,041`), aliases (`Bombay` `15,687`, `Bangalore` `11,578`, `BLR` `11,501`, `Gurgaon` `9,228`, `Hyd` `9,035`), and lowercase (`mumbai` `15,577`, `gurugram` `9,088`). | Mapped via explicit strip + lowercase lookup; 0 unmapped rows. |
| **DQ-C** | Mixed UTC & IST timestamps | `102,224` raw rows (`source_system = 'legacy_pos'`) are UTC (`YYYY-MM-DDTHH:MM:SSZ`), while `238,025` raw rows (`source_system = 'app'`) are IST naive (`YYYY-MM-DD HH:MM:SS`). | Confirmed 1:1 match between `source_system == 'legacy_pos'` and trailing `'Z'`, and verified against duplicate pairs where `legacy_pos` lags `app` by exact `-05:30`. |
| **DQ-D** | Midnight misclassification from unparsed UTC | Comparing naive raw timestamp hour against true IST hour misclassifies `15,602` clean delivered `legacy_pos` orders (`8,835` true night orders classified as day; `6,767` true day orders classified as night — including `3,438` pre-launch orders that falsely appear in 00:00–03:59 UTC!). | Crosstab of raw hour vs IST hour across `DELIVERED` rows. |
| **DQ-E** | Refunds as separate negative rows with `+6h` timestamp shift | `10,128` raw `REFUNDED` rows (`10,005` after deduplication) have negative `gmv` (`-3,166.67` to `-24.55`), `order_id = <base_order_id>-R`, `discount = 0`, `delivery_fee = 0`, `delivered_minutes = NULL`, and `created_at_ist` stamped **exactly 360 minutes (6 hours) after** the parent `DELIVERED` order. | Naive filtering on the refund row's own timestamp flips `4,303` refunds across Night/Day, `33` across the Launch boundary, and pushes `36` past Week 16 end. Must join on `base_order_id`. |
| **DQ-F** | Synthetic QA test orders | `917` raw rows (`886` DELIVERED, `31` CANCELLED; including `17` duplicate test rows) with `is_test = True`, `order_id` starting with `T`, `customer_id = 'C_TEST_QA'`, `gmv = 1.00`. Notably, `171` test rows have `discount > gmv` (`up to 75.00`). | Verified 0 non-test rows have `gmv <= 10` or non-`O` order IDs. |
| **DQ-G** | Status filtering & structural nulls | `8,793` raw `CANCELLED` rows (`8,691` real after removing `101` dups and `31` test rows minus `1` test dup? — exact post-dedup counts verified in cleaning pipeline) and `10,128` raw `REFUNDED` rows have `delivered_minutes = NULL` (`18,921` total nulls). `promo_code` is `NULL` on `280,899` raw rows (normal non-promo orders + all refunds). | `DELIVERED` orders have 0 nulls in `delivered_minutes` and all financial/key columns. |
| **DQ-H** | Data type casting & column semantics | `created_at` is stored as text across mixed ISO-8601 UTC and space-separated IST formats; `delivered_minutes` is `float64` due to `NaN` in cancelled/refunded rows; `signup_date` and `assigned_at` are string dates. | Cast to timezone-aware `Asia/Kolkata` timestamps / SQL `TIMESTAMP` (IST) and typed integers/decimals. |
