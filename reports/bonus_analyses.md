# Zippto Night Owl — Bonus Analyses Report (+30 Marks)

**Prepared:** 2026-12-24  
**Modules:** [src/bonus_analyses.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/bonus_analyses.py), [src/ask_the_data.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/ask_the_data.py)  
**Interactive UI:** Integrated into Tab 5 of [dashboard/app.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/dashboard/app.py)

---

## Bonus A — Cross-Day Habit Analysis
**Question:** *Do customers who place night orders also order more during daytime?*

- **Methodology (Controlling for Selection Bias):** Comparing night buyers (`n = 8,968`) directly to non-night users (`n = 33,032`) risks confounding if heavy app users naturally order more in every daypart. We therefore perform:
  1. **Pre-Launch (`Weeks 1–8`) Baseline & Difference-in-Differences (DiD)** comparing post-launch vs. pre-launch daytime orders.
  2. **Exact Stratum Matching** by `(city, exact pre-launch daytime order count bucket)` covering all `8,968` night adopters against comparable non-night peers.
  3. **Cross-check with Experimental ITT** (`free_delivery` vs. `control` daytime orders/user from M4).

| Comparison Method | Night Adopters | Comparable Non-Night | Difference | Statistical Test | Verdict |
|---|---:|---:|---:|---|---|
| Unadjusted Post-Launch Day Orders (W9–W16) | 3.439 | 3.437 | +0.002 | Welch `p = 0.9602` | No daytime lift |
| Unadjusted Pre-Launch Day Orders (W1–W8) | 3.454 | 3.399 | +0.055 | Welch `p = 0.1302` | Balanced baseline |
| Raw Difference-in-Differences (`Post − Pre`) | -0.015 | +0.038 | -0.053 | Welch `p = 0.0889` | Slightly negative / null |
| **Matched on City × Pre-Launch Order Bucket** | **3.439** | **3.470** | **-0.031** | `SE = 0.0285`, **`p = 0.2707`** | **No daytime habit spillover** |

- **Night Frequency Tier Check:** Daytime post-launch orders are virtually flat across `0` (`3.437`), `1` (`3.425`), `2–3` (`3.448`), and `4+` (`3.434`) night orders. Combined with M4's ITT result (`p = 0.2752` on daytime orders), **late-night ordering does not drive higher daytime order frequency**.

---

## Bonus B — Four-Week Night Demand Forecast (Weeks 17–20)
**Time Series:** `56` daily post-launch night order totals (`2026-09-28` to `2026-11-22`).  
**Diagnostics:** Linear trend shows a modest downward drift of **-1.04 orders/day** (`p = 9.43e-6`) driven by Week 9 launch spike stabilization (`3,946` → `3,538`–`3,637` plateau). Day-of-week ANOVA is weak (`F = 0.733`, `p = 0.625`; daily means `509.5` Thu to `538.5` Wed).

### Out-of-Sample 14-Day Holdout Validation (Train W9–W14 → Test W15–W16)
| Model | Holdout MAE | Holdout RMSE | Holdout MAPE (%) | Selection Note |
|---|---:|---:|---:|---|
| **Damped Holt-Winters (Add Trend + 7d Season)** | 15.49 | **20.27** | 3.12% | **Best RMSE** — captures Week 12–16 plateau |
| 14-Day Moving Average | **14.50** | 22.13 | **2.94%** | Strong flat baseline |
| Linear Trend + Day-of-Week OLS | 23.60 | 26.70 | 4.61% | Over-extrapolates early Week 9 drop |
| Seasonal Naive (Last Week) | 19.36 | 27.33 | 3.91% | Noisy to 1-week variance |

### Weeks 17–20 Predictions (Primary: Damped Holt-Winters with 2,000-Path Simulated Intervals)
| Week | Date Range | Primary Forecast (Orders) | 80% Prediction Interval | 95% Prediction Interval | Linear OLS Lower-Bound Reference |
|---:|---|---:|---|---|---:|
| **17** | `2026-11-23` to `2026-11-29` | **3,543.5** | `[3,462.1, 3,633.6]` | `[3,413.9, 3,679.1]` | 3,435.6 |
| **18** | `2026-11-30` to `2026-12-06` | **3,539.9** | `[3,448.4, 3,620.0]` | `[3,410.7, 3,670.3]` | 3,384.0 |
| **19** | `2026-12-07` to `2026-12-13` | **3,537.5** | `[3,448.5, 3,623.1]` | `[3,404.0, 3,666.3]` | 3,332.4 |
| **20** | `2026-12-14` to `2026-12-20` | **3,536.1** | `[3,448.5, 3,626.2]` | `[3,400.6, 3,668.1]` | 3,280.8 |

**Limitations:** Only 8 post-launch weeks (`56` daily points) are observed, precluding annual/holiday seasonality estimation. Crucially, if Zippto adopts our CFO recommendation to end the `₹0` free-delivery waiver or consolidate Hyderabad/Gurugram hubs, demand will shift discontinuously below this status-quo baseline.

---

## Bonus C — Safe "Ask the Data" Natural-Language Interface
Implemented in [src/ask_the_data.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/ask_the_data.py) and live in Tab 5 of the Streamlit dashboard:
- **Zero Arbitrary SQL Risk:** Natural-language queries are mapped deterministically via keyword routing strictly onto `7` vetted, read-only SQL templates (`night_vs_day_cm`, `city_ranking_night`, `store_night_breakdown`, `hourly_economics`, `experiment_summary`, `weekly_novelty_trend`, `refund_and_sla`).
- **Strict Validator (`validate_read_only_sql`):** Blocks multi-statement semicolons, SQL comments (`--`, `/*`), and all destructive/DDL/DML keywords (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `CREATE`, `ATTACH`, `COPY`, `PRAGMA`, etc.), verified by automated injection tests in [tests/test_bonus_analyses.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/tests/test_bonus_analyses.py).
