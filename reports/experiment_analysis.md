# Zippto Night Owl — Free-Delivery Experiment Analysis (M4)

**Prepared:** 2026-12-24  
**Module:** [src/experiment_analysis.py](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/src/experiment_analysis.py)  
**Notebook:** [notebooks/03_experiment_analysis.ipynb](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/notebooks/03_experiment_analysis.ipynb)  
**Data Outputs:** [data/processed/m4_experiment_results.json](file:///c:/Users/ponvr/Documents/CCE/4TH%20-%20YEAR_EVEN_SEM/zippto-night-owl/data/processed/m4_experiment_results.json)  

---

## 1. Executive Conclusion

The randomized free-delivery waiver (`₹0` vs. `₹25` delivery fee during `00:00–03:59 IST`) generated a statistically significant **+14.86% cumulative lift** in night orders per assigned user (`0.7467` vs. `0.6501`, `p = 1.66e-10`), **but failed both strategically and financially**:

1. **Pure Novelty Effect — Zero Sustained Lift by Week 16:** Treatment lift peaked at **+36.57%** in Launch Week 9 (`p < 0.0001`), decayed by **-4.26 percentage points per week** (`R² = 0.814`, `p = 0.0022`), and **collapsed to -0.03% in Week 16** (`0.0842` vs. `0.0843`, `p = 0.9940`).
2. **Did Not Expand New Night Users or Daytime Habit:** Night conversion (`21.53%` vs. `21.18%`, `p = 0.377`) and daytime orders/user (`3.454` vs. `3.421`, `p = 0.275`) did not change significantly; the waiver solely subsidized extra repeat orders among existing night buyers (`3.469` vs. `3.070` orders/converter, `p = 2.17e-29`).
3. **Destroys Profit:** Waiving ₹25 cuts Variable Contribution Margin per night order by **-41.8%** (`+₹34.43` vs. `+₹59.13`, `p < 1e-300`), causing **Variable CM per assigned user to fall by -₹12.73** at night (`95% CI: [-₹14.35, -₹11.12]`, `p = 7.31e-54`) and **-₹7.75 overall** across Night + Day (`p = 0.0140`).

---

## 2. Randomization Integrity & Pre-Treatment Balance Audit

All `42,000` users in `customers.csv` have an exact 1:1 unique record in `experiment_assignment.csv` (`0` missing, `0` duplicates, all `assigned_at = 2026-09-28`).

| Check | `free_delivery` | `control` | Difference | Test Statistic & p-value | Verdict |
|---|---:|---:|---:|---|---|
| **Assigned Users (SRM Check)** | 21,098 (50.23%) | 20,902 (49.77%) | +196 users | Binomial `p = 0.3413` | Pass (No SRM) |
| **City Stratification** | Ben 7,255 / Mum 6,387 / Gur 3,729 / Hyd 3,727 | Ben 7,119 / Mum 6,254 / Gur 3,798 / Hyd 3,731 | Balanced | `χ² = 2.41`, `p = 0.4925` | Pass (Balanced) |
| **Pre-Launch Orders / User (W1–W8)** | 3.4076 | 3.4141 | -0.0065 | Welch `p = 0.8257`, MWU `p = 0.5467` | Pass (Balanced) |
| **Pre-Launch GMV / User (W1–W8)** | ₹1,961.78 | ₹1,972.91 | -₹11.13 | Welch `p = 0.5337`, MWU `p = 0.7694` | Pass (Balanced) |
| **Tenure at Launch (Days)** | 253.62 | 256.57 | -2.95 days | Welch `p = 0.0088`, `d = -0.026` | Minor imbalance (tiny `d`) |
| **Pre-Launch Active Rate (W1–W8)** | 86.82% | 85.77% | +1.05 pp | Two-prop `z = 3.13`, `p = 0.0017` | Minor imbalance |
| **Treatment Exposure Compliance** | 100% paid `₹0` (15,754/15,754 night orders) | 100% paid `₹25` (13,589/13,589 night orders) | Perfect compliance | — | 0% crossover |

**Sensitivity Check (Covariate-Adjusted OLS with HC3 Robust SEs):** Controlling simultaneously for `city`, `tenure_days_at_launch`, `pre_orders`, and `pre_active` confirms virtually identical causal treatment estimates (`night_orders/user` coef = `+0.0969`, `p = 1.47e-10`; `night_var_cm/user` coef = `-₹12.75`, `p = 4.53e-54`; `total_var_cm/user` coef = `-₹7.42`, `p = 0.0042`).

---

## 3. Intention-to-Treat (ITT) Metrics, 95% CIs & Statistical Tests

All user-level ITT metrics use all **21,098 `free_delivery`** and **20,902 `control`** assigned users (`N = 42,000`) as denominators.

| Metric | `free_delivery` | `control` | Abs. Diff [95% CI] | % Lift | p-value (Test) | Effect Size (`d`) | Stat. Sig? | Business Sig? |
|---|---:|---:|---:|---:|---|---|---:|---:|
| **Any Post-Launch Conversion (%)** | 89.50% | 89.46% | +0.04 pp `[-0.55, +0.63]` | +0.05% | `0.8909` (z-test) | — | No | No |
| **Night Conversion Rate (%)** | 21.53% | 21.18% | +0.35 pp `[-0.43, +1.14]` | +1.67% | `0.3773` (z-test) | — | No | No |
| **Night Repeat Rate (≥2 / ≥1 Night Users)** | 88.11% | 83.26% | +4.85 pp `[+3.41, +6.30]` | +5.83% | `5.15e-11` (z-test) | — | Yes | Low (decays) |
| **Night Orders / Assigned User (Q12)** | 0.7467 | 0.6501 | +0.0966 `[+0.0670, +0.1262]` | **+14.86%** | `1.66e-10` (Welch) / `0.0160` (MWU) | `+0.062` | Yes | **Negative ROI** |
| **Day Orders / Assigned User** | 3.4539 | 3.4213 | +0.0326 `[-0.0260, +0.0912]` | +0.95% | `0.2752` (Welch) / `0.9189` (MWU) | `+0.011` | No | No spillover |
| **Total Orders / Assigned User** | 4.2006 | 4.0714 | +0.1292 `[+0.0635, +0.1949]` | +3.17% | `0.0001` (Welch) / `0.0177` (MWU) | `+0.038` | Yes | Driven by night |
| **Night Orders / Night Converter** | 3.4685 | 3.0703 | +0.3982 `[+0.3291, +0.4674]` | +12.97% | `2.17e-29` (Welch) / `9.45e-30` (MWU) | `+0.238` | Yes | Subsidy frequency |
| **Night AOV (User-Clustered Mean)** | ₹473.89 | ₹474.34 | -₹0.45 `[-₹6.45, +₹5.56]` | -0.09% | `0.8845` (Welch) / `0.4128` (MWU) | `-0.003` | No | No basket lift |
| **Night AOV (Order-Level)** | ₹475.54 | ₹474.54 | +₹0.99 `[-₹4.19, +₹6.18]` | +0.21% | `0.7072` (Welch) / `0.8323` (MWU) | `+0.004` | No | No basket lift |
| **Night GMV / Assigned User** | ₹355.09 | ₹308.51 | +₹46.57 `[+₹32.03, +₹61.11]` | +15.10% | `3.47e-10` (Welch) | `+0.061` | Yes | Unprofitable GMV |
| **Total GMV / Assigned User** | ₹2,346.43 | ₹2,272.46 | +₹73.97 `[+₹35.99, +₹111.95]` | +3.25% | `0.0001` (Welch) | `+0.037` | Yes | Margin-dilutive |
| **Night Variable CM / Order** | +₹34.43 | +₹59.13 | -₹24.70 `[-₹25.86, -₹23.54]` | **-41.77%** | `<1e-300` (Welch) | `-0.489` | Yes | **Margin collapse** |
| **Night Full CM / Order** | -₹35.74 | -₹11.17 | -₹24.57 `[-₹25.88, -₹23.26]` | — | `6.70e-290` (Welch) | `-0.430` | Yes | **Severe loss** |
| **Night Variable CM / Assigned User** | **+₹25.71** | **+₹38.44** | **-₹12.73** `[-₹14.35, -₹11.12]` | **-33.13%** | `7.31e-54` (Welch) | `-0.151` | Yes | **-₹268.7k loss** |
| **Night Full CM / Assigned User** | **-₹26.69** | **-₹7.26** | **-₹19.43** `[-₹20.81, -₹18.05]` | — | `5.10e-166` (Welch) | `-0.269` | Yes | **-₹409.9k loss** |
| **Total Variable CM / User (Night+Day)** | **+₹354.37** | **+₹362.12** | **-₹7.75** `[-₹13.93, -₹1.57]` | **-2.14%** | `0.0140` (Welch) / `0.0004` (MWU) | `-0.024` | Yes | **Net value destruction** |
| **Total Full CM / User (Night+Day)** | **+₹301.97** | **+₹316.41** | **-₹14.45** `[-₹20.58, -₹8.31]` | **-4.57%** | `3.90e-06` (Welch) | `-0.045` | Yes | **Net value destruction** |

> **Why we report both Variable CM and Full CM per user:** Fixed dark-store overhead (`₹2,060,800`) is shared across both arms on the same `16` night-enabled stores (`allocated_cost_per_order` scales mechanically with order count). Therefore, **Variable CM per assigned user (`-₹12.73`, `p = 7.31e-54`)** isolates the exact marginal economic impact of the free-delivery fee waiver without fixed-cost allocation artifacts—and BOTH show unambiguous profit destruction.

---

## 4. Weekly Novelty-Effect Analysis (Weeks 9–16)

| Week (Since Launch) | Free Deliv Orders/User | Control Orders/User | Abs Lift [95% CI] | % Lift | Welch p-value | Conv % Lift | Night Var CM Diff/User |
|---:|---:|---:|---|---:|---:|---:|---:|
| **Week 9 (W1)** | 0.1084 | 0.0794 | +0.0290 `[+0.0222, +0.0358]` | **+36.57%** | `<0.0001` | +29.68% | -₹0.84 (`p=0.0001`) |
| **Week 10 (W2)** | 0.1003 | 0.0789 | +0.0214 `[+0.0149, +0.0280]` | **+27.19%** | `<0.0001` | +20.71% | -₹1.26 (`p<0.0001`) |
| **Week 11 (W3)** | 0.0954 | 0.0851 | +0.0103 `[+0.0037, +0.0169]` | +12.05% | `0.0023` | +8.24% | -₹1.78 (`p<0.0001`) |
| **Week 12 (W4)** | 0.0904 | 0.0790 | +0.0114 `[+0.0051, +0.0177]` | +14.42% | `0.0004` | +10.95% | -₹1.59 (`p<0.0001`) |
| **Week 13 (W5)** | 0.0883 | 0.0801 | +0.0082 `[+0.0019, +0.0145]` | +10.19% | `0.0112` | +7.80% | -₹1.71 (`p<0.0001`) |
| **Week 14 (W6)** | 0.0917 | 0.0815 | +0.0102 `[+0.0038, +0.0166]` | +12.51% | `0.0017` | +9.46% | -₹1.63 (`p<0.0001`) |
| **Week 15 (W7)** | 0.0880 | 0.0819 | +0.0061 `[-0.0003, +0.0125]` | +7.47% | `0.0620` | +6.21% | -₹1.78 (`p<0.0001`) |
| **Week 16 (W8)** | 0.0842 | 0.0843 | -0.0000 `[-0.0063, +0.0063]` | **-0.03%** | `0.9940` | -3.38% | **-₹2.15 (`p<0.0001`)** |

- **Novelty decay slope:** `-4.26 pp/week` (`p = 0.0022`, `R² = 0.814`). By Week 16, `control` matches `free_delivery` order frequency (`0.0843` vs `0.0842`), proving the free-delivery incentive created **short-lived launch novelty, not durable habit advantage**, while locking in `-₹2.15/user/week` of ongoing fee giveaway.

---

## 5. City-Level Heterogeneous Treatment Effects

| City | Free Deliv Users | Control Users | Free Deliv Night Ord/User | Control Night Ord/User | % Lift | Welch p-value | Night Var CM Diff/User |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 7,255 | 7,119 | 0.7359 | 0.6646 | +10.74% | `0.0057` | -₹12.94 (`p<1e-10`) |
| **Mumbai** | 6,387 | 6,254 | 0.7681 | 0.6503 | +18.12% | `<0.0001` | -₹12.55 (`p<1e-10`) |
| **Gurugram** | 3,729 | 3,798 | 0.7654 | 0.6280 | +21.88% | `0.0001` | -₹10.58 (`p<1e-10`) |
| **Hyderabad** | 3,727 | 3,731 | 0.7124 | 0.6449 | +10.47% | `0.0558` | -₹14.85 (`p<1e-10`) |

Every city experiences statistically significant **negative** Night Variable CM impact (`-₹10.58` to `-₹14.85/user`) from waiving the ₹25 delivery fee.

---

## 6. Methodological Distinctions, Causal Scope & Limitations

1. **Correlation vs. Causation:** Comparing `free_delivery` vs. `control` under ITT provides valid causal estimates of the fee waiver because assignment was randomized across `42,000` users (`SRM p = 0.3413`, robust under covariate adjustment). By contrast, observing that night repeaters also order during daytime (`85.7%` night repeat rate) is **correlational** (self-selection of high-intent power users)—it does *not* imply night delivery caused daytime loyalty.
2. **Statistical vs. Business Significance:** With `N = 42,000`, small effect sizes (`Cohen's d = 0.062` for night orders/user) achieve `p < 1e-9`. Statistically significant volume lift (`+14.86%`) is **financially harmful** because marginal unit margin drops by `41.8%` (`-₹24.70/order`).
3. **Assigned Treatment (ITT) vs. Actual Exposure (TOT / Compliers):** Compliance among night orderers is `100%` (`15,754/15,754` treated orders paid `₹0`; `13,589/13,589` control orders paid `₹25`). However, `78.6%` of assigned users never placed a night order and therefore experienced zero treatment exposure.
4. **Key Limitations & SUTVA Considerations:**
   - **Shared Store & Rider Capacity (SUTVA interference):** Both arms order from the same `16` night-enabled stores and `240` riders; surging Week 9 treated orders could slightly affect SLA or cannibalize control capacity at peak moments.
   - **Minor Baseline Imbalance:** `free_delivery` had `+1.05 pp` pre-launch active buyer share (`p = 0.0017`) and `-2.95` days tenure (`p = 0.0088`), though covariate-adjusted OLS verified conclusions are unchanged.
   - **8-Week Horizon:** Post-launch observation covers 8 weeks (`2026-09-28` to `2026-11-22`); longer-term habit retention beyond Week 16 cannot be directly observed without post-experiment tracking.
