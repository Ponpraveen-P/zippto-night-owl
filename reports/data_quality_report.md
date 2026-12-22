# Zippto Night Owl — Data Quality Report (M1)

**Prepared:** 2026-12-22  
**Pipeline Source:** [src/clean_data.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/clean_data.py) & [sql/01_data_cleaning.sql](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/sql/01_data_cleaning.sql)  
**Notebook:** [notebooks/01_data_quality.ipynb](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/notebooks/01_data_quality.ipynb)  
**Verification:** 6/6 automated tests passing in [tests/test_data_cleaning.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/tests/test_data_cleaning.py) (100% SQL ↔ Python parity)

---

## 1. Executive Summary

Raw `orders.csv` contains **340,249 rows** across 16 weeks (`2026-08-03` to `2026-11-22` IST order placement). Raw files in `data/raw/` were preserved untouched and audited systematically for planted and structural data-quality anomalies. After non-overlapping deduplication, test-order exclusion, city normalization, mixed UTC/IST timestamp standardization, lifecycle status separation, and `-R` refund linkage:

- **335,647** unique non-test event records remain (`DELIVERED`, `REFUNDED`, `CANCELLED`).
- **316,981** cleaned **delivered orders** remain across all 16 weeks (`173,726` post-launch since `2026-09-28 00:00 IST`: `29,343` Night + `144,383` Day).
- **10,005** cleaned **refund rows** link 100% to parent delivered orders (gross GMV `₹179,631,206.20` − refunds `₹3,374,553.45` = Net GMV `₹176,256,652.75`).
- **8,661** cleaned **cancelled orders** are separated cleanly into `data/cleaned/cancelled_orders.csv`.

---

## 2. Mandatory Data-Quality Waterfall Summary (Zero Double-Counting)

To prevent double-counting rows affected by multiple issues (specifically, `17` synthetic test rows that were also duplicated), structural row removals are ordered sequentially and non-overlapping, followed by in-place standardization applied to the remaining clean rows:

| Issue | Rows affected | Cleaning method | Rows remaining |
|---|---:|---|---:|
| Raw `orders.csv` baseline | 340,249 | Read-only ingestion from `data/raw/orders.csv` | 340,249 |
| **A. Duplicate order records** | 3,702 | Normalize `city` and `created_at` (IST) first; deduplicate deterministically on `(order_id, status)` keeping canonical `app` row (`1,133` exact full-row duplicates + `2,569` cross-system/spelling-variant duplicates; includes `17` test duplicates and `3,685` non-test duplicates) | 336,547 |
| **F. Synthetic QA test orders** | 900 | Remove `is_test = TRUE` (`917` raw test rows minus `17` already deduplicated in Step A; all have `order_id LIKE 'T%'`, `customer_id = 'C_TEST_QA'`, `gmv = 1.00`) | 335,647 |
| **G. Cancelled orders (lifecycle filter)** | 8,661 | Separate `status = 'CANCELLED'` (`delivered_minutes = NULL`) into `data/cleaned/cancelled_orders.csv` | 326,986 |
| **E. Negative refund adjustment rows** | 10,005 | Separate `status = 'REFUNDED'` (`order_id LIKE '%-R'`, `gmv < 0`) into `data/cleaned/refunds_cleaned.csv` and aggregate onto parent `DELIVERED` order via `base_order_id` | **316,981** |
| **B. City spellings & trailing whitespace (in-place)** | 100,985 *(102,359 raw)* | `TRIM()` + `LOWER()` + canonical dictionary map across 13 variants (including `20,665` raw rows with trailing spaces in `'bengaluru '` and `'hyderabad '`); 0 rows dropped | 316,981 |
| **C. Mixed UTC & IST timestamps (in-place)** | 100,118 *(102,224 raw)* | Parse `source_system = 'legacy_pos'` (`Z` suffix) as UTC and convert to `Asia/Kolkata` (`+05:30`); parse `source_system = 'app'` directly as IST; 0 rows dropped | 316,981 |
| **D. Midnight classification correction (in-place)** | 15,484 *(17,710 raw)* | Re-classify Night (`00:00–03:59 IST`) using converted `created_at_ist` instead of naive raw timestamp strings; prevents `15,484` delivered-order Night/Day misclassifications | 316,981 |
| **H. Referential integrity & cross-table city check** | 0 *(after test removal)* | Verified 100% FK match (`orders` → `customers`, `stores`, `riders`) and 0 cross-city mismatches across tables once `C_TEST_QA` is excluded | 316,981 |
| **I. Data type & structural null standardization** | 316,981 | Cast `created_at_ist` to `TIMESTAMP`, `delivered_minutes` to `INTEGER` (0 nulls on `DELIVERED`), `gmv`/`discount`/`delivery_fee` to numeric; retain `promo_code = NULL` as "No Promo" | 316,981 |

---

## 3. Detailed Investigation Notes (Issues A–J)

### A. Duplicate Order Records (`3,702` rows removed)
- **Why naive deduplication fails:** Calling `orders.drop_duplicates()` across all 15 columns removes only **1,133** rows (`30.6%` of actual duplicates). The remaining **2,569** duplicate pairs represent the exact same `(order_id, status)` ingested across two systems (`app` in IST vs `legacy_pos` in UTC) and/or captured with different city spellings (e.g., `mumbai` vs `Mumbai`, `Bengaluru` vs `Bangalore`).
- **Verification:** After normalizing city spellings and converting `legacy_pos` timestamps from UTC to IST, all **3,702** `(order_id, status)` duplicate groups have **zero conflicting values** across `customer_id`, `store_id`, `rider_id`, canonical `city`, `created_at_ist`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, and `is_test`.
- **Breakdown:** `3,461` real `DELIVERED` + `16` test `DELIVERED` + `123` `REFUNDED` + `101` real `CANCELLED` + `1` test `CANCELLED` = `3,702` total duplicate rows removed (`3,685` non-test duplicates).

### B. Inconsistent City Spellings & Whitespace (`13` raw values → `4` canonical cities)
- Raw `orders.csv` contains `13` unique city strings, including trailing whitespace on **20,665** raw rows (`'bengaluru '`: `11,624`; `'hyderabad '`: `9,041`), historical aliases (`Bombay`: `15,687`; `Bangalore`: `11,578`; `BLR`: `11,501`; `Gurgaon`: `9,228`; `Hyd`: `9,035`), and lowercase variants (`mumbai`: `15,577`; `gurugram`: `9,088`).
- Normalization achieves **100% agreement** (`0` mismatches) with `stores.city`, `riders.city`, and `customers.city`.

### C & D. Mixed UTC/IST Timestamps & Midnight Misclassification
- **Dataset evidence (not guesswork):**
  1. Format check: Every `legacy_pos` row (`102,224` raw rows) ends with ISO UTC `'Z'` (`YYYY-MM-DDTHH:MM:SSZ`), while every `app` row (`238,025` raw rows) has naive format `YYYY-MM-DD HH:MM:SS`.
  2. Empirical pair proof: Across cross-system duplicate `order_id` pairs (`app` + `legacy_pos`), `legacy_pos` consistently lags `app` by **exactly 5 hours 30 minutes** (`-05:30`).
  3. Business sanity check: Before `2026-09-28 00:00 IST` (pre-launch Weeks 1–8), raw unparsed timestamps falsely show `3,438` `legacy_pos` orders in `00:00–03:59` (`05:30–09:29 IST`). After proper UTC→IST conversion, **0** night orders exist before `2026-09-28` and **0** night orders exist at `night_enabled = FALSE` stores!
- **Impact:** Converting `legacy_pos` UTC to IST fixes **15,484** clean delivered orders whose Night/Day classification flips (`8,835` true night orders falsely appearing as day in `18:30–22:29 UTC`, plus `6,649` true day orders falsely appearing as night in `00:00–03:59 UTC` on canonicalized rows).

### E. Refunds as Negative Rows & `+6 Hour` Timestamp Shift
- All `10,005` cleaned `REFUNDED` rows (`10,128` raw) have negative `gmv` (`-₹3,166.67` to `-₹24.55`, `20%–100%` of parent order GMV), `discount = 0`, `delivery_fee = 0`, `delivered_minutes = NULL`, and `order_id` suffixed with `-R`.
- **Critical discovery:** Every `REFUNDED` row is stamped **exactly 360 minutes (6 hours) after** its parent `DELIVERED` order. Filtering refunds by the refund row's own `created_at_ist` instead of joining via `base_order_id = REPLACE(order_id, '-R', '')` misattributes:
  - **4,303** refunds between Night and Day (e.g., a 01:00 IST night order refunded at 07:00 IST daytime),
  - **33** refunds across the launch boundary (`2026-09-28 00:00 IST`), and
  - **36** refunds past Week 16 end (`2026-11-23 00:00–05:03 IST`).
- Therefore, all refund metrics are strictly attributed via `base_order_id` to the parent `DELIVERED` order's IST timestamp, Night/Day classification, city, and store.

### F–J. Test Orders, Nulls, Relationships, Data Types, and Calendar Spine
- **Test orders:** `917` raw rows (`900` unique) have `is_test = TRUE`, `customer_id = 'C_TEST_QA'`, `order_id LIKE 'T%'`, `gmv = ₹1.00`, and `171` rows where `discount > gmv`. All excluded.
- **Missing values:** `delivered_minutes` has `18,921` raw nulls—exclusively `CANCELLED` (`8,793`) + `REFUNDED` (`10,128`). Clean `DELIVERED` orders have **0 nulls** in all numeric/key fields. `promo_code` is `NULL` when no promo was applied (`SAVE15` or `NIGHT15`).
- **Store-night calendar spine:** Created explicit `store_nights_calendar` (`16` night-enabled stores × `56` post-launch nights = `896` store-nights). Every store-night had between `10` and `66` night delivered orders (`0` zero-order store-nights in the full dataset, though maintaining the spine ensures zero-order segments remain accounted for under filters).
- **Non-ordering customers:** Of `42,000` customers in `customers.csv` and `experiment_assignment.csv`, `1,598` placed 0 raw non-test orders; all `42,000` assigned users are preserved in `customers_experiment.parquet` and `dim_experiment` for valid Intention-to-Treat (ITT) denominators.
