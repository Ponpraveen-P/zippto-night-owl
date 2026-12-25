# Zippto Night Owl — AI Usage, Verification & Analytical Judgment Log (M7)

**Prepared:** 2026-12-24  
**Policy:** Transparent disclosure of AI assistance, independent validation checks, genuine AI mistakes observed and corrected, and human analytical decisions. No mistakes were fabricated.

---

## 1. Where AI Assisted

1. **Exploratory Profiling & Schema Discovery:** Generated Python profiling scripts to inspect `orders.csv` (`340,249` rows), `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, and `cost_sheet.json` without assuming column names upfront.
2. **SQL & Pipeline Engineering:** Drafted modular Python modules (`src/clean_data.py`, `src/unit_economics.py`, `src/experiment_analysis.py`, `src/bonus_analyses.py`, `src/ask_the_data.py`) alongside parallel DuckDB SQL scripts (`sql/01_data_cleaning.sql`, `sql/02_contribution_margin.sql`, `sql/03_twelve_business_questions.sql`).
3. **Statistical & Forecasting Workflows:** Structured Welch t-tests, Mann-Whitney U tests, two-proportion z-tests, covariate-adjusted OLS (`HC3` SEs), weekly novelty-decay regressions, matched cross-day habit comparisons, and Damped Holt-Winters vs. OLS/moving-average forecasting.
4. **BI Dashboard & Reporting:** Built the multi-tab Streamlit + Plotly dashboard (`dashboard/app.py`, `components/metrics.py`, `components/charts.py`), executed Jupyter notebooks (`nbclient`), and formatted PDF/Markdown reports.

---

## 2. How Every AI-Generated Output Was Checked

1. **Independent Cross-Engine Verification (DuckDB SQL vs. Pandas):** Every core metric (`316,981` delivered orders, `3,702` duplicates removed, `102,224` UTC rows, `₹176.26M` 16-week Net GMV, `-₹24.36` Night CM/order, `+14.855%` experiment lift) was computed independently in DuckDB SQL and Pandas and enforced by automated `pytest` assertions (`tests/test_data_cleaning.py`, `tests/test_unit_economics_and_questions.py`).
2. **Raw Record & Offset Auditing:** Inspected actual cross-system duplicate pairs (`O0000129`, `O0000438`) to verify the exact `-05:30` offset between `legacy_pos` (UTC) and `app` (IST), and inspected `-R` refund rows to confirm their exact `+360` minute timestamp lag relative to parent orders.
3. **Financial & Calendar-Spine Reconciliation:** Verified that `SUM(store_costs)` across cities, stores, weeks, and overall Night vs. Day sums cleanly to `896 × ₹2,300 = ₹2,060,800.00`, and checked that `discount` and `refund_amount` were never double-subtracted.
4. **End-to-End UI & Notebook Execution:** Executed all `.ipynb` notebooks via `nbclient`, ran `AppTest` across default/Dark Theme/16-week switches, and verified live `streamlit run` HTTP `200` responses plus 20+ automated tests.

---

## 3. Genuine AI Mistakes Observed and Corrected During This Build

The following real mistakes occurred during development and were caught through output auditing and automated testing:

1. **Unprinted Store-Level `net_gmv` Values Drafted in Initial M2 Report (`reports/unit_economics_report.md`):**
   - *What happened:* When drafting the 16-store table in Section 5 of `reports/unit_economics_report.md`, the AI populated `net_gmv` and `variable_cm_per_order` before printing the exact `store_night` table from `data/processed/m2_m3_results.json` (e.g., drafting `₹579,886.99` for `SHYD02` and `₹1,153,081.03` for `SBEN02`).
   - *How it was caught & fixed:* When verifying the JSON output directly in `task-184`, DuckDB reported `₹582,548.13` for `SHYD02` and `₹1,154,348.45` for `SBEN02` (with exact matching `cm_total = -₹69,562.51`). Section 5 of `reports/unit_economics_report.md` was immediately corrected to match the printed DuckDB output verbatim and re-checked.
2. **Chart Function Naming & `AppTest` Path Bugs (`dashboard/components/charts.py`, `tests/test_experiment_and_dashboard.py`):**
   - *What happened:* The AI defined `chart_11_weekly_treatment_trend` in `charts.py` while importing `chart_11_weekly_treatment_effect` in `dashboard/app.py` and tests, and passed a CWD-relative path `"dashboard/app.py"` to Streamlit's `AppTest.from_file(...)` inside `tests/`.
   - *How it was caught & fixed:* Running `pytest` and `AppTest` raised an immediate `ImportError` and a `FileNotFoundError` (`tests/dashboard/app.py`, because Streamlit resolves `AppTest` relative paths from the calling test file). Both were fixed (`chart_11_weekly_treatment_effect` and `PROJECT_ROOT / "dashboard" / "app.py"`) and verified with `13/13` passing tests.
3. **Read-Only SQL Validator Newline Bug (`src/ask_the_data.py`):**
   - *What happened:* `validate_read_only_sql` originally checked `upper.startswith("SELECT ")`, which falsely rejected multi-line template strings beginning with `SELECT\n`.
   - *How it was caught & fixed:* Testing all 7 templates caught the `ValueError` immediately; replaced with regex `re.match(r"^(SELECT|WITH)\b", stripped, re.IGNORECASE)` and verified all 7 templates pass while destructive/commented SQL still raises `ValueError`.
4. **PowerShell Quoting, Deprecated Warnings & ReportLab PDF Glyph Rendering:**
   - *What happened:* Inline `\"` escapes inside PowerShell `python -c` failed syntax parsing; `dashboard/app.py` emitted Streamlit deprecation warnings for `use_container_width=True`; `bonus_analyses.py` used `.dt.dayofweek` instead of `.dt.day_of_week`; and ReportLab's built-in `Helvetica` font (`WinAnsiEncoding`) rendered `₹` and `≥` as missing-glyph squares (`■`) in the first PDF build.
   - *How it was caught & fixed:* Visual screenshot inspection of `reports/cfo_memo.pdf` caught the `■` glyphs immediately; added `_ascii_safe()` normalization (`₹` → `Rs.`, `≥` → `>=`) in `src/generate_pdfs.py`, replaced `use_container_width=True` with `width="stretch"`, and updated to `.dt.day_of_week`.
5. **Live Browser QA Visual Contrast & Cloud Dependency Audit (`dashboard/app.py`, `charts.py`, `requirements.txt`):**
   - *What happened:* Headless `AppTest` and `pytest` passed cleanly, yet live Chromium inspection caught Light-Theme Plotly faint white/gray axis text (caused by Streamlit's default `theme="streamlit"` overriding `plotly_white` under a dark OS browser), overlapping y-tick labels on Chart 12's dual subplot, KPI text wrapping at `1280×800`, and `numpy==2.5.5` pinning `Requires-Python >= 3.12` which could break a Python 3.11 cloud container.
   - *How it was caught & fixed:* Browser visual QA + `importlib.metadata` check caught all items; added `.streamlit/config.toml`, passed `theme=None` on all Plotly charts, enabled `shared_yaxes=True` on Chart 12, refined responsive KPI/legend margins, and relaxed `requirements.txt` to compatible `>=` bounds.

---

## 4. Analytical Decisions Requiring Human Judgment

1. **Deduplication Order & Cross-System Equivalence:** Recognizing that naive 15-column `drop_duplicates()` missed `2,569` cross-system/spelling-variant duplicates (`3,702` total) and deciding to canonicalize city + IST before deduplicating on `(order_id, status)`.
2. **Refund Attribution via Parent Order (`base_order_id`):** Discovering the exact `+360` minute lag on `-R` refund rows and choosing to inherit the parent order's timestamp/Night-Day/Launch flag rather than misclassifying `4,303` refunds across Night/Day and `33` across Launch.
3. **Primary Refund Accounting Convention + 3-Way Sensitivity:** Choosing **Net-GMV Margin** (`0.22 × (Net GMV − Discount) + Delivery Fee`) as primary so `₹18.83L` of refunds are not silently ignored, while disclosing literal Gross-GMV (`-₹21.52`) and Full Refund Write-Off (`-₹34.44`) alongside it.
4. **Variable CM vs. Allocated Fixed Store Cost in Experiment Evaluation:** Choosing **Variable CM per assigned user (`-₹12.73/user`)** as the cleanest causal profit metric for the A/B test because shared dark-store fixed overhead (`₹2,060,800`) distributes mechanically with order count across arms.
5. **Rejecting Headline Volume Lift Based on Novelty Collapse & City Triage:** Looking past the headline `+14.86%` cumulative lift after discovering the Week 16 collapse to `-0.03%` (`p = 0.994`), and separating profitable paid-delivery cities (Bengaluru `+₹7.57`, Mumbai `+₹1.33`) from sub-scale cities (Hyderabad `-₹54.67`, Gurugram `-₹53.49`) instead of recommending a blunt company-wide shutdown.
