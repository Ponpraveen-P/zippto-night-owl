# Zippto Night Owl — Unit Economics & Contribution Margin Report (M2)

**Prepared:** 2026-12-24  
**SQL Layer:** [sql/02_contribution_margin.sql](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/sql/02_contribution_margin.sql)  
**Python Module:** [src/unit_economics.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/unit_economics.py)  
**Notebook:** [notebooks/02_unit_economics.ipynb](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/notebooks/02_unit_economics.ipynb)  
**Validation:** Reconciled 100% across DuckDB views, Pandas, and [tests/test_unit_economics_and_questions.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/tests/test_unit_economics_and_questions.py)

---

## 1. Executive Financial Verdict

During the 8 post-launch weeks (`2026-09-28 00:00 IST` through `2026-11-22 23:59 IST`, Weeks 9–16):

- **Night operations (`00:00–03:59 IST`) are losing money overall:** **-₹24.36 per order** (**-₹714,893.05** total contribution margin across `29,343` delivered night orders).
- **Day operations (`06:00–23:59 IST`) are strongly profitable:** **+₹94.88 per order** (**+₹13,699,481.55** total contribution margin across `144,383` delivered day orders).
- **Crucial nuance — Night IS variable-margin positive (`+₹45.87/order`) and profitable in Bengaluru & Mumbai under paid delivery (`₹25`):** Night losses stem from two distinct, fixable drivers:
  1. **The Free-Delivery experiment (`₹0` vs `₹25`):** Eliminating the ₹25 delivery fee turns both Bengaluru (`+₹7.57` control → `-₹15.56` free delivery) and Mumbai (`+₹1.33` control → `-₹23.67` free delivery) negative.
  2. **Sub-scale dark-store utilization in Gurugram & Hyderabad:** Night fixed store overhead (`₹2,300/store-night` across `896` store-nights = `₹2,060,800`) averages `₹51.16/order` in Bengaluru (`44.96` orders/store-night) and `₹57.42/order` in Mumbai (`40.06` orders/store-night), but spikes to `₹98.34/order` in Gurugram (`23.39` orders/store-night) and `₹101.80/order` in Hyderabad (`22.59` orders/store-night).

---

## 2. Cost-Sheet Conventions & Refund Accounting Reconciliation

From [cost_sheet.json](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/data/raw/cost_sheet.json) and `cost_rider_by_hour.csv`:
- **Gross margin on goods:** `22%` (`0.22`) applied after promotional discounts (`discount` is NOT already subtracted from `gmv` in raw data; verified max `discount / gmv = 0.15`, capped at ₹75).
- **Delivery fee revenue:** Added directly (`₹15` Day; `₹25` Night Control; `₹0` Night Free Delivery).
- **Hourly rider cost:** `₹58.00` (hours `0–3`), `₹42.00` (hours `4–5`, `22–23`), `₹34.00` (hours `6–21`).
- **Packaging cost:** `₹7.00` per delivered order.
- **Night store fixed cost:** `₹2,300.00` per night-enabled store per night since `2026-09-28` (`16 stores × 56 nights = 896 store-nights = ₹2,060,800.00`). All city, store, weekly, and overall aggregations anchor fixed store cost on `store_nights_calendar` (`896` rows) so any zero-order store-nights are never dropped (`0` zero-order store-nights exist at the full-dataset level; minimum `10`, maximum `66`, mean `32.75` orders/store-night).

### Refund Accounting Sensitivity (3-Way Reconciliation)
In `orders.csv`, refunds appear as separate negative-`gmv` rows (`status = 'REFUNDED'`, `discount = 0`, `delivery_fee = 0`). Because `cost_sheet.json` states `"Net revenue = 22% of (GMV - discount) + delivery fee"` while `orders.csv` stores refunds as negative GMV rows, we adopt **Net-GMV Basis** (`GMV - Refunds`) as primary and reconcile all three conventions below:

| Convention | Net Revenue Formula | Night CM/Order | Night Total CM | Day CM/Order | Day Total CM | Worst City (Night CM/Order) |
|---|---|---:|---:|---:|---:|---|
| **Primary (Net-GMV Margin)** | `0.22 * (Net GMV - Discount) + Delivery Fee` | **-₹24.36** | **-₹714,893.05** | **+₹94.88** | **+₹13,699,481.55** | **Hyderabad (-₹54.67)** |
| Sensitivity 1 (Gross-GMV Literal) | `0.22 * (GMV - Discount) + Delivery Fee` | -₹21.52 | -₹631,513.43 | +₹97.17 | +₹14,030,313.76 | Hyderabad (-₹52.14) |
| Sensitivity 2 (Full Refund Write-Off) | `0.22 * (GMV - Discount) + Delivery Fee - Refund` | -₹34.44 | -₹1,010,511.71 | +₹86.76 | +₹12,526,531.01 | Hyderabad (-₹63.64) |

> **Result invariance:** All three accounting conventions yield the exact same directional conclusions—Night is negative overall, Day is strongly positive, and Hyderabad is the most negative city per night order.

---

## 3. Night vs. Day Unit Economics Waterfall (Post-Launch, Weeks 9–16)

| Component | Night (Total INR) | Night (Per Order) | Day (Total INR) | Day (Per Order) | Night − Day Gap |
|---|---:|---:|---:|---:|---:|
| **Delivered Orders** | **29,343** | — | **144,383** | — | -115,040 |
| Gross GMV | ₹13,940,154.26 | ₹475.08 | ₹83,063,651.18 | ₹575.30 | -₹100.22 |
| Less: Refunds | ₹378,998.28 | ₹12.92 | ₹1,503,782.75 | ₹10.42 | +₹2.50 |
| **Net GMV** | **₹13,561,155.98** | **₹462.16** | **₹81,559,868.43** | **₹564.89** | **-₹102.73** |
| Less: Promotional Discounts | ₹318,078.94 | ₹10.84 | ₹1,693,106.82 | ₹11.73 | -₹0.89 |
| **22% Goods Margin (`0.22 × (Net GMV − Disc)`)** | ₹2,913,476.95 | ₹99.29 | ₹17,570,687.55 | ₹121.69 | -₹22.40 |
| Plus: Delivery Fee Collected | ₹339,725.00 | ₹11.58 | ₹2,165,745.00 | ₹15.00 | -₹3.42 |
| **Net Revenue** | **₹3,253,201.95** | **₹110.87** | **₹19,736,432.55** | **₹136.69** | **-₹25.83** |
| Less: Rider Cost | ₹1,701,894.00 | ₹58.00 | ₹5,026,270.00 | ₹34.81 | +₹23.19 |
| Less: Packaging Cost | ₹205,401.00 | ₹7.00 | ₹1,010,681.00 | ₹7.00 | ₹0.00 |
| **Variable Contribution Margin** | **+₹1,345,906.95** | **+₹45.87** | **+₹13,699,481.55** | **+₹94.88** | **-₹49.01** |
| Less: Night Store Fixed Cost (`896 × ₹2,300`) | ₹2,060,800.00 | ₹70.23 | ₹0.00 | ₹0.00 | +₹70.23 |
| **Contribution Margin (Primary)** | **-₹714,893.05** | **-₹24.36** | **+₹13,699,481.55** | **+₹94.88** | **-₹119.25** |

---

## 4. City-Wise Night & Day Performance + Breakeven Volume

| City | Night Orders | Store-Nights | Orders / Store-Night | Breakeven Orders / Store-Night | Night AOV (GMV) | Night Variable CM / Order | Night Store Cost / Order | Night CM / Order | Night Total CM | Day CM / Order |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Hyderabad** | 5,061 | 224 | 22.59 | 48.81 | ₹478.21 | +₹47.12 | ₹101.80 | **-₹54.67** | -₹276,700.42 | +₹94.91 |
| **Gurugram** | 5,239 | 224 | 23.39 | 51.28 | ₹471.39 | +₹44.85 | ₹98.34 | **-₹53.49** | -₹280,221.90 | +₹95.35 |
| **Mumbai** | 8,973 | 224 | 40.06 | 51.02 | ₹472.94 | +₹45.08 | ₹57.42 | **-₹12.34** | -₹110,717.87 | +₹94.83 |
| **Bengaluru** | 10,070 | 224 | 44.96 | 49.49 | ₹477.32 | +₹46.47 | ₹51.16 | **-₹4.69** | -₹47,252.86 | +₹94.67 |

### Night Unit Economics Split by Experiment Arm (Why Delivery Fee Matters)

| City | Control Orders (₹25 Fee) | Control Var CM / Order | Control Full CM / Order | Control Total CM | Free-Delivery Orders (₹0 Fee) | Free-Deliv Var CM / Order | Free-Deliv Full CM / Order | Free-Deliv Total CM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 4,731 | +₹58.82 | **+₹7.57** | **+₹35,817.03** | 5,339 | +₹35.53 | -₹15.56 | -₹83,069.89 |
| **Mumbai** | 4,067 | +₹58.96 | **+₹1.33** | **+₹5,419.33** | 4,906 | +₹33.57 | -₹23.67 | -₹116,137.21 |
| **Gurugram** | 2,385 | +₹58.06 | -₹40.16 | -₹95,786.20 | 2,854 | +₹33.82 | -₹64.62 | -₹184,435.71 |
| **Hyderabad** | 2,406 | +₹61.10 | -₹40.42 | -₹97,241.35 | 2,655 | +₹34.46 | -₹67.59 | -₹179,459.06 |

- **Key Insight:** At a ₹25 delivery fee (`control`), variable CM rises to `₹58.06–₹61.10/order`, lowering breakeven volume from ~50 orders/store-night to **~39 orders/store-night**. Bengaluru (`44.96`) and Mumbai (`40.06`) already clear that bar and turn profitable (`+₹7.57` and `+₹1.33`), whereas Gurugram (`23.39`) and Hyderabad (`22.59`) operate at nearly half breakeven scale.

---

## 5. Store-Wise Night Profitability (All 16 Night-Enabled Stores, 56 Nights Each)

| Store ID | City | Night Orders | Orders / Night | Net GMV (INR) | Variable CM / Order | Store Cost / Order | Full CM / Order | Total Night CM (INR) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `SHYD02` | Hyderabad | 1,240 | 22.14 | ₹582,548.13 | +₹47.77 | ₹103.87 | -₹56.10 | -₹69,562.51 |
| `SHYD00` | Hyderabad | 1,260 | 22.50 | ₹579,696.08 | +₹46.34 | ₹102.22 | -₹55.89 | -₹70,415.93 |
| `SGUR00` | Gurugram | 1,269 | 22.66 | ₹585,589.30 | +₹45.65 | ₹101.50 | -₹55.85 | -₹70,872.59 |
| `SHYD01` | Hyderabad | 1,263 | 22.55 | ₹589,942.97 | +₹47.28 | ₹101.98 | -₹54.69 | -₹69,079.52 |
| `SGUR03` | Gurugram | 1,322 | 23.61 | ₹602,074.69 | +₹44.10 | ₹97.43 | -₹53.33 | -₹70,496.82 |
| `SGUR01` | Gurugram | 1,340 | 23.93 | ₹607,099.86 | +₹43.35 | ₹96.12 | -₹52.77 | -₹70,706.95 |
| `SHYD03` | Hyderabad | 1,298 | 23.18 | ₹609,840.52 | +₹47.12 | ₹99.23 | -₹52.11 | -₹67,642.45 |
| `SGUR02` | Gurugram | 1,308 | 23.36 | ₹607,391.30 | +₹46.37 | ₹98.47 | -₹52.10 | -₹68,145.54 |
| `SMUM03` | Mumbai | 2,245 | 40.09 | ₹1,008,318.29 | +₹42.85 | ₹57.37 | -₹14.53 | -₹32,610.46 |
| `SMUM00` | Mumbai | 2,169 | 38.73 | ₹1,010,817.19 | +₹46.36 | ₹59.38 | -₹13.02 | -₹28,250.40 |
| `SMUM01` | Mumbai | 2,248 | 40.14 | ₹1,026,509.94 | +₹44.67 | ₹57.30 | -₹12.62 | -₹28,377.20 |
| `SMUM02` | Mumbai | 2,311 | 41.27 | ₹1,078,506.62 | +₹46.44 | ₹55.73 | -₹9.29 | -₹21,479.81 |
| `SBEN02` | Bengaluru | 2,494 | 44.54 | ₹1,154,348.45 | +₹46.05 | ₹51.64 | -₹5.59 | -₹13,942.37 |
| `SBEN03` | Bengaluru | 2,471 | 44.12 | ₹1,146,114.49 | +₹46.65 | ₹52.12 | -₹5.47 | -₹13,521.62 |
| `SBEN00` | Bengaluru | 2,517 | 44.95 | ₹1,158,081.44 | +₹45.99 | ₹51.17 | -₹5.18 | -₹13,035.90 |
| `SBEN01` | Bengaluru | 2,588 | 46.21 | ₹1,214,276.71 | +₹47.16 | ₹49.77 | -₹2.61 | -₹6,752.97 |

---

## 6. Hourly Band & Weekly Profitability Trends

### Hourly Economics (Post-Launch, IST)
- **00:00–03:59 IST (Night):** Every hour is negative (`-₹24.17` at `00h`, `-₹24.41` at `01h`, `-₹24.32` at `02h`, `-₹25.10` at `03h`), driven by ₹58 rider cost, ₹473–₹477 AOV, and ~₹70–₹71 allocated store overhead. Volume drops steeply across the night (`12,281` at `00h` → `8,796` at `01h` → `5,303` at `02h` → `2,963` at `03h`).
- **04:00–05:59 IST:** Zero operations/orders.
- **06:00–21:59 IST (Core Day):** Strongly profitable (`+₹94.44` to `+₹97.01` per order) with ₹34 rider cost and ₹569–₹581 AOV.
- **22:00–23:59 IST (Late Evening):** Profitable (`+₹87.26` at `22h`, `+₹88.33` at `23h`), absorbing the ₹42 late-evening rider tier cleanly without night store overhead.

### Weekly Trajectory (Weeks 9–16 Post-Launch)

| Week | Night Orders | Night CM / Order | Night Total CM (INR) | Day Orders | Day CM / Order | Day Total CM (INR) |
|---:|---:|---:|---:|---:|---:|---:|
| 9 | 3,946 | -₹21.44 | -₹84,607.36 | 18,008 | +₹95.22 | +₹1,714,742.29 |
| 10 | 3,766 | -₹22.45 | -₹84,531.52 | 18,143 | +₹94.83 | +₹1,720,482.57 |
| 11 | 3,791 | -₹22.05 | -₹83,603.74 | 18,177 | +₹94.58 | +₹1,719,247.93 |
| 12 | 3,560 | -₹26.82 | -₹95,488.10 | 18,097 | +₹94.78 | +₹1,715,227.84 |
| 13 | 3,538 | -₹26.67 | -₹94,363.73 | 17,884 | +₹94.67 | +₹1,693,025.18 |
| 14 | 3,637 | -₹24.31 | -₹88,409.17 | 18,157 | +₹94.42 | +₹1,714,443.59 |
| 15 | 3,567 | -₹26.49 | -₹94,505.31 | 17,981 | +₹95.63 | +₹1,719,487.02 |
| 16 | 3,538 | -₹25.26 | -₹89,384.13 | 17,936 | +₹94.94 | +₹1,702,825.13 |

- Notice Night volume peaked in **Week 9 launch (`3,946` orders)** and declined by **10.3% to `3,538` orders in Week 16**, worsening fixed-cost leverage (`-₹21.44` → `-₹25.26`/order). Night is **not** organically scaling toward profitability under the current structure.
