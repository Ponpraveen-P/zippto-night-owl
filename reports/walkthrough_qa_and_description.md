# Zippto Night Owl — Submission Description & AI Walkthrough Prep (25 Q&As)

---

## Official Three-Line Project Description (Round 2 Submission)

1. Audited `340,249` raw grocery order records across four Indian cities to determine whether Zippto's midnight-to-4 AM delivery expansion and randomized free-delivery experiment build profitable customer habits or destroy unit margin.
2. Built an end-to-end DuckDB SQL + Python pipeline, statistical A/B audit, and interactive Streamlit/Plotly intelligence dashboard reconciling data quality, full store-night fixed-cost allocation (`₹2,300/store-night`), and weekly novelty decay.
3. Proved night orders currently lose `-₹24.36/order` (`-₹714.9K` total) solely due to the ₹0 delivery-fee waiver (whose lift collapsed to `-0.03%` by Week 16) and half-scale dark stores in Hyderabad (`-₹54.67`) and Gurugram (`-₹53.49`), guiding an immediate switch to paid delivery in profitable Bengaluru (`+₹7.57`) and Mumbai (`+₹1.33`) plus hub consolidation in losing cities.

---

## 25 AI Walkthrough Interview Questions & Beginner-Friendly Answers

### Data Engineering & Cleaning (Q1–Q7)

**1. Why did you choose this cleaning order instead of running `drop_duplicates()` straight away?**  
Because naive 15-column `drop_duplicates()` only catches `1,133` exact duplicates and misses `2,569` duplicates where the same `(order_id, status)` appeared once in `app` (IST) and once in `legacy_pos` (UTC) with different city spellings (like `mumbai` vs `Mumbai`). By normalizing city names and converting timestamps to IST *first*, deduplicating on `(order_id, status)` cleanly caught all `3,702` duplicates with zero conflicting fields.

**2. How did you identify UTC and IST timestamps without guessing?**  
Two concrete proofs from the data: first, `source_system = 'legacy_pos'` (`102,224` raw rows) matches trailing `'Z'` ISO timestamps 1-for-1; second, when an order appeared in both `app` and `legacy_pos`, the `legacy_pos` timestamp was *always* exactly `5 hours 30 minutes` earlier than the `app` timestamp. Also, after converting UTC to IST, all false pre-launch "night" orders disappeared completely (`0` night orders in Weeks 1–8).

**3. How did you avoid double-counting rows affected by multiple data-quality issues?**  
We built a strict sequential waterfall: starting from `340,249` raw rows, we removed `3,702` duplicates first (`336,547` remaining) — noting transparently that `17` of those duplicates belonged to `is_test = TRUE` rows — then removed the `900` remaining unique test rows (`917 - 17 = 900`), leaving `335,647` clean real records. City spelling fixes (`100,985` clean rows) and UTC→IST conversions (`100,118` clean rows) were tracked as in-place fixes without subtracting rows twice.

**4. How did you validate duplicate removal?**  
First, we verified mathematically that after canonicalizing city and IST timestamp, all `3,702` `(order_id, status)` duplicate groups had zero differing values across every remaining column. Second, automated `pytest` checks assert `order_id` uniqueness in `delivered_orders.csv` (`316,981` rows) and 100% count/sum parity between DuckDB SQL and Pandas.

**5. Why did you link `REFUNDED` rows using `order_id` instead of filtering them by their own timestamp?**  
Every `REFUNDED` row (`10,005` cleaned) has `order_id` ending in `-R` and is stamped **exactly 360 minutes (6 hours) after** its parent `DELIVERED` order. If you filter by the refund's own timestamp instead of joining `REPLACE(order_id, '-R', '')` to the parent order, `4,303` refunds flip between Night and Day, `33` cross the `2026-09-28` launch boundary, and `36` spill past Week 16 (`2026-11-23`).

**6. How did you verify city spelling normalization across tables?**  
After trimming trailing whitespace (`20,665` raw rows like `'bengaluru '` and `'hyderabad '`) and mapping all `13` raw variants (`Bombay`, `Bangalore`, `BLR`, `Gurgaon`, `Hyd`, etc.) to `4` canonical cities, we joined orders to `stores.csv`, `riders.csv`, and `customers.csv` and verified **0 cross-table city mismatches** on all `335,647` non-test rows.

**7. Why are `1,598` customers in `customers.csv` absent from `orders.csv`, and why do we keep them?**  
They are registered Zippto customers who never placed an order during the 16-week window. Every single one of the `42,000` customers is in `experiment_assignment.csv`, so keeping non-ordering users is mandatory for Intention-to-Treat (ITT) experiment metrics (`Q12`), where the denominator must be all assigned users (`21,098` and `20,902`), not only buyers.

---

### Unit Economics & SQL Logic (Q8–Q13)

**8. How did you calculate contribution margin and why didn't you subtract full GMV as revenue?**  
Per `cost_sheet.json`, Zippto is a grocery retailer earning a `22%` gross margin on discounted goods plus the delivery fee: `Net Revenue = 0.22 × (Net GMV − Discount) + Delivery Fee`, minus `Rider Cost` (`₹58` Night `0–3`, `₹42` `4–5/22–23`, `₹34` `6–21`), `Packaging` (`₹7`), and `Night Store Cost`. Subtracting 100% of GMV or double-subtracting discounts would violate the cost sheet.

**9. How did you handle refunds in contribution margin, and does the choice change the conclusion?**  
Because `orders.csv` represents refunds as separate negative-`gmv` rows (`discount = 0`, `delivery_fee = 0`), we used **Net-GMV Margin** (`0.22 × (Net GMV − Discount) + Delivery Fee` → Night `-₹24.36`, Day `+₹94.88`) as primary, and reconciled it alongside **Gross-GMV literal** (`-₹21.52` / `+₹97.17`) and **Full Refund Write-Off** (`-₹34.44` / `+₹86.76`). All three produce the exact same business conclusion and city ranking (`Hyderabad` worst).

**10. How did you allocate store-night costs, including zero-order store-nights?**  
We built an explicit calendar spine (`store_nights_calendar`) by cross-joining all `16` `night_enabled = TRUE` stores with all `56` post-launch nights (`896` store-nights × `₹2,300` = `₹2,060,800`). Every city, store, weekly, and overall aggregation joins against this spine so zero-order store-nights are never dropped by an inner join. (In the full dataset, all `896` store-nights happened to receive between `10` and `66` orders, so `0` store-nights had zero orders.)

**11. If night orders are `-₹24.36/order`, why not shut down midnight delivery everywhere?**  
Because Variable Contribution Margin *before* fixed store overhead is **+₹45.87/order**! Once we split by experiment arm, under paid ₹25 delivery (`control`), **Bengaluru (`+₹7.57/order`) and Mumbai (`+₹1.33/order`) are already profitable**, clearing their `~39` orders/store-night breakeven bar. Losses are concentrated in the `₹0` delivery subsidy and half-scale cities Hyderabad (`22.59`/night, `-₹54.67`) and Gurugram (`23.39`/night, `-₹53.49`).

**12. How did you calculate night repeat rate (`Q8`)?**  
We counted clean delivered post-launch night orders per `customer_id`, found `8,968` distinct customers with `>=1` night order, and found `7,687` placed `>=2` night orders (`7,687 / 8,968 = 85.72%`).

**13. Why did you use DuckDB SQL alongside Pandas?**  
DuckDB lets us execute standard analytical SQL scripts (`01_data_cleaning.sql`, `02_contribution_margin.sql`, `03_twelve_business_questions.sql`) directly on local CSV/Parquet files with zero external database setup, while automated `pytest` tests enforce 100% numeric parity between SQL views and Pandas/Dashboard outputs.

---

### Experiment & Statistical Analysis (Q14–Q20)

**14. How did you verify randomization?**  
We ran a 4-part check across all `42,000` assigned users: (1) zero missing or duplicate assignments; (2) Sample Ratio Mismatch binomial test on `21,098` vs `20,902` (`50.23%`, `p = 0.3413` → pass); (3) Chi-square city balance (`p = 0.4925` → pass); and (4) Weeks 1–8 pre-launch baseline balance (`pre_orders p = 0.8257`, `pre_gmv p = 0.5337`). Because tenure (`-2.95 days`, `p = 0.0088`) and pre-launch active share (`+1.05 pp`, `p = 0.0017`) had tiny differences, we verified with **covariate-adjusted OLS (`HC3` SEs)** that causal estimates barely changed (`+0.0969` orders/user, `-₹12.75` Variable CM/user).

**15. What statistical tests did you choose and why?**  
We paired **Welch's two-sample t-test** (robust to unequal variance and large-sample valid via CLT on `N = 42,000`) with **Mann-Whitney U** (non-parametric check for zero-inflated skewed order counts) for continuous/count metrics, **two-proportion z-tests** for conversion/repeat rates, and **OLS with HC3 standard errors** for covariate sensitivity and weekly novelty slope. For customer AOV, we evaluated **customer-mean AOV** alongside order-level tests so repeat orders from the same user didn't inflate precision.

**16. What does the 95% confidence interval for Night Variable CM per user mean in plain English?**  
The `95% CI` for the effect of waiving the ₹25 delivery fee on Night Variable CM per assigned user is **`[-₹14.35, -₹11.12]`** (point estimate `-₹12.73`). In plain terms, under repeated randomizations of this same experiment, 95% of such intervals would contain the true causal effect—and the entire interval lies far below zero, leaving virtually zero doubt that free delivery loses money.

**17. Could the headline `+14.86%` experiment result (`Q12`) be misleading?**  
Yes—in three ways! First, **novelty decay:** weekly lift collapsed from `+36.57%` in Week 9 down to `-0.03%` in Week 16 (`p = 0.994`), so the 8-week average hides that the effect already died. Second, **statistical vs. business significance:** `p = 1.66e-10` doesn't mean profitable—variable CM fell `-₹12.73/user`. Third, **no new-user acquisition:** night conversion rate didn't move (`21.53%` vs `21.18%`, `p = 0.377`); it mainly subsidized extra trips for existing night shoppers.

**18. Why distinguish Intention-to-Treat (ITT) from actual treatment exposure?**  
ITT analyzes every user by their random assignment (`21,098` vs `20,902`), preserving randomization and unbiased causal inference. Restricting analysis only to users who placed night orders mixes treatment with post-assignment selection. Among actual night orders, fee compliance was `100%` (`₹0` vs `₹25`).

**19. What is the difference between correlation and causation in your findings?**  
In the randomized experiment, comparing `free_delivery` vs `control` is **causal** because assignment was random. In Bonus A (cross-day habits), comparing users who chose to order at night vs non-night users is **observational/correlational**—even after matching on city and pre-launch order buckets (`p = 0.2707`), unmeasured lifestyle changes could differ, though both matched DiD (`-0.031`) and the randomized ITT (`p = 0.2752`) agree there is no daytime habit spillover.

**20. Why use Variable CM per user rather than Allocated Full CM per user when comparing A/B arms?**  
Fixed dark-store costs (`₹2,060,800`) don't vary by which user received a free-delivery badge—they are shared across both arms. Dividing fixed costs per order mechanically charges fewer fixed rupees per order to whichever arm places more orders, artificially distorting the incremental profit of the fee waiver. Variable CM (`-₹12.73/user`) measures true marginal cash flow impact.

---

### Dashboard, AI Judgment & Improvements (Q21–Q25)

**21. How does the Streamlit dashboard guarantee exact agreement with SQL and avoid exposing raw data?**  
`src/build_dashboard_data.py` pre-aggregates DuckDB's verified `order_unit_economics` table into `1.56 MB` of anonymous multi-dimensional Parquet cubes (`data/dashboard/`) and verifies exact arithmetic parity in `pytest`. Thus Streamlit runs fast locally and on Streamlit Community Cloud without uploading `orders.csv` (`36.9 MB`).

**22. How does your "Ask the Data" interface prevent SQL injection or destructive queries?**  
It never passes raw user text directly to SQL execution. It routes questions via keyword scoring to `7` predefined, read-only SQL templates and enforces `validate_read_only_sql()` to block semicolons, comments, and any DDL/DML keywords (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, etc.).

**23. What did AI generate, and how did you verify it?**  
AI assisted with Python profiling scripts, DuckDB SQL queries, statistical test wrappers, Streamlit/Plotly UI components, and Markdown/PDF drafting. Every analytical output was independently checked via Pandas vs. DuckDB reconciliation tests, raw row inspections (`O0000129`, `-R` lag checks), notebook executions, and `18` automated `pytest` assertions.

**24. Give one actual mistake AI made during this project.**  
When first drafting the 16-store table in `reports/unit_economics_report.md`, AI filled unprinted `net_gmv` values (`₹579,886.99` for `SHYD02`) before printing the actual DuckDB `store_night` result (`₹582,548.13`). Inspecting `m2_m3_results.json` immediately caught the discrepancy, and the table was corrected and re-verified. We also caught a function-name mismatch in `charts.py` and an `AppTest` relative path issue via `pytest`.

**25. What would you improve with more time?**  
(1) Model store-level rider dispatch concurrency and dynamic surge pricing between `00:00–02:00` vs `02:00–04:00`; (2) run a geo-clustered / switchback store experiment to eliminate shared-rider SUTVA interference; (3) test a `₹499` cart-minimum free-delivery threshold in Bengaluru & Mumbai to boost night AOV (`₹475 → ₹550+`); and (4) track customer cohorts past Week 16 to evaluate longer-term retention.
