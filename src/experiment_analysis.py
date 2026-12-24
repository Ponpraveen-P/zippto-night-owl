"""Experiment & Statistical Analysis (M4) for Zippto Night Owl.

Validates randomization (SRM + pre-launch covariate balance), computes full ITT
metrics across all 42,000 assigned users, executes parametric and non-parametric
hypothesis tests with 95% CIs and effect sizes, checks weekly novelty effects,
and exports reproducible JSON results for notebooks, reports, dashboard, and tests.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

from src.config import PROCESSED_DIR


def _welch_ci_and_tests(a: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Compare treatment array `a` against control array `b` (Welch t, MWU, Cohen d, 95% CI)."""
    n_a, n_b = len(a), len(b)
    mean_a, mean_b = float(np.mean(a)), float(np.mean(b))
    var_a, var_b = float(np.var(a, ddof=1)), float(np.var(b, ddof=1))
    diff = mean_a - mean_b
    se = float(np.sqrt(var_a / n_a + var_b / n_b))
    # Welch-Satterthwaite degrees of freedom
    num = (var_a / n_a + var_b / n_b) ** 2
    den = ((var_a / n_a) ** 2) / (n_a - 1) + ((var_b / n_b) ** 2) / (n_b - 1)
    df_w = float(num / den) if den > 0 else float(n_a + n_b - 2)
    t_crit = float(stats.t.ppf(0.975, df_w))
    ci_low = diff - t_crit * se
    ci_high = diff + t_crit * se

    t_stat, p_welch = stats.ttest_ind(a, b, equal_var=False)
    u_stat, p_mwu = stats.mannwhitneyu(a, b, alternative="two-sided")

    pooled_sd = float(np.sqrt(((n_a - 1) * var_a + (n_b - 1) * var_b) / (n_a + n_b - 2)))
    cohen_d = diff / pooled_sd if pooled_sd > 0 else 0.0
    rel_lift_pct = (100.0 * diff / mean_b) if mean_b != 0 else 0.0

    return {
        "free_delivery_mean": mean_a,
        "control_mean": mean_b,
        "abs_diff": diff,
        "rel_lift_pct": rel_lift_pct,
        "se": se,
        "ci_95_low": ci_low,
        "ci_95_high": ci_high,
        "t_stat": float(t_stat),
        "p_value_welch": float(p_welch),
        "u_stat": float(u_stat),
        "p_value_mwu": float(p_mwu),
        "cohen_d": float(cohen_d),
    }


def _proportion_z_test(k_a: int, n_a: int, k_b: int, n_b: int) -> dict[str, float]:
    """Two-sample z-test for proportions with Wald 95% CI on difference."""
    p_a = k_a / n_a
    p_b = k_b / n_b
    diff = p_a - p_b
    p_pool = (k_a + k_b) / (n_a + n_b)
    se_pool = float(np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_a + 1.0 / n_b)))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    se_unpooled = float(np.sqrt(p_a * (1.0 - p_a) / n_a + p_b * (1.0 - p_b) / n_b))
    ci_low = diff - 1.959963984540054 * se_unpooled
    ci_high = diff + 1.959963984540054 * se_unpooled
    rel_lift = (100.0 * diff / p_b) if p_b > 0 else 0.0
    return {
        "free_delivery_rate": p_a,
        "control_rate": p_b,
        "abs_diff": diff,
        "rel_lift_pct": rel_lift,
        "ci_95_low": ci_low,
        "ci_95_high": ci_high,
        "z_stat": float(z_stat),
        "p_value": p_val,
    }


def run_experiment_analysis() -> dict[str, Any]:
    """Run complete M4 randomization audit, ITT metrics, tests, and weekly novelty analysis."""
    orders = pd.read_parquet(PROCESSED_DIR / "order_unit_economics.parquet")
    users = pd.read_parquet(PROCESSED_DIR / "customers_experiment.parquet")
    users["signup_date_dt"] = pd.to_datetime(users["signup_date"])
    ref_date = pd.Timestamp("2026-09-28")
    users["tenure_days_at_launch"] = (ref_date - users["signup_date_dt"]).dt.days

    # 1. Assignment Integrity & Sample Ratio Mismatch (SRM) Check
    n_users = len(users)
    n_unique_users = int(users["customer_id"].nunique())
    n_missing_arm = int(users["experiment_group"].isna().sum())
    arm_counts = users["experiment_group"].value_counts().to_dict()
    n_treat = int(arm_counts["free_delivery"])
    n_ctrl = int(arm_counts["control"])
    srm_test = stats.binomtest(n_treat, n=n_users, p=0.5, alternative="two-sided")

    # Covariate balance: City & Tenure
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(city_ct)

    t_mask = users["experiment_group"] == "free_delivery"
    tenure_bal = _welch_ci_and_tests(
        users.loc[t_mask, "tenure_days_at_launch"].to_numpy(dtype=float),
        users.loc[~t_mask, "tenure_days_at_launch"].to_numpy(dtype=float),
    )

    # Pre-launch (Weeks 1-8) Behavioral Balance (A/A historical check)
    pre = orders[~orders["since_launch"]].copy()
    pre_user = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_refund=("refund_amount", "sum"),
            pre_discount=("discount", "sum"),
            pre_on_time=("is_on_time", "mean"),
        )
    )
    pre_full = users[["customer_id", "experiment_group"]].merge(pre_user, on="customer_id", how="left")
    for col in ["pre_orders", "pre_gmv", "pre_refund", "pre_discount"]:
        pre_full[col] = pre_full[col].fillna(0.0)
    pre_full["pre_active"] = (pre_full["pre_orders"] > 0).astype(int)

    pre_t = pre_full[pre_full["experiment_group"] == "free_delivery"]
    pre_c = pre_full[pre_full["experiment_group"] == "control"]
    pre_orders_bal = _welch_ci_and_tests(pre_t["pre_orders"].to_numpy(), pre_c["pre_orders"].to_numpy())
    pre_gmv_bal = _welch_ci_and_tests(pre_t["pre_gmv"].to_numpy(), pre_c["pre_gmv"].to_numpy())
    pre_active_bal = _proportion_z_test(
        int(pre_t["pre_active"].sum()), len(pre_t), int(pre_c["pre_active"].sum()), len(pre_c)
    )

    # 2. Post-Launch ITT User-Level Metrics (all 42,000 assigned users)
    post = orders[orders["since_launch"]].copy()
    post_night = post[post["is_night"]].copy()
    post_day = post[~post["is_night"]].copy()

    # Verify treatment compliance on actual delivery_fee
    compliance_ct = pd.crosstab(post_night["experiment_group"], post_night["delivery_fee"]).to_dict()

    agg_all = post.groupby("customer_id", as_index=False).agg(
        total_orders=("order_id", "count"),
        total_gmv=("gmv", "sum"),
        total_net_gmv=("net_gmv", "sum"),
        total_var_cm=("variable_cm", "sum"),
        total_full_cm=("contribution_margin", "sum"),
    )
    agg_night = post_night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_delivery_fee=("delivery_fee", "sum"),
        night_var_cm=("variable_cm", "sum"),
        night_full_cm=("contribution_margin", "sum"),
    )
    agg_day = post_day.groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_var_cm=("variable_cm", "sum"),
    )

    itt = (
        users[["customer_id", "city", "experiment_group", "tenure_days_at_launch"]]
        .merge(agg_all, on="customer_id", how="left")
        .merge(agg_night, on="customer_id", how="left")
        .merge(agg_day, on="customer_id", how="left")
    )
    zero_cols = [
        "total_orders", "total_gmv", "total_net_gmv", "total_var_cm", "total_full_cm",
        "night_orders", "night_gmv", "night_net_gmv", "night_delivery_fee", "night_var_cm", "night_full_cm",
        "day_orders", "day_gmv", "day_var_cm",
    ]
    itt[zero_cols] = itt[zero_cols].fillna(0.0)
    itt["converted_any"] = (itt["total_orders"] >= 1).astype(int)
    itt["converted_night"] = (itt["night_orders"] >= 1).astype(int)
    itt["repeat_night_overall"] = (itt["night_orders"] >= 2).astype(int)

    t_df = itt[itt["experiment_group"] == "free_delivery"]
    c_df = itt[itt["experiment_group"] == "control"]

    # Statistical tests across key ITT & order-level metrics
    tests_summary: dict[str, Any] = {
        "any_conversion_rate": _proportion_z_test(int(t_df["converted_any"].sum()), len(t_df), int(c_df["converted_any"].sum()), len(c_df)),
        "night_conversion_rate": _proportion_z_test(int(t_df["converted_night"].sum()), len(t_df), int(c_df["converted_night"].sum()), len(c_df)),
        "night_repeat_rate_among_converters": _proportion_z_test(
            int((t_df["night_orders"] >= 2).sum()),
            int((t_df["night_orders"] >= 1).sum()),
            int((c_df["night_orders"] >= 2).sum()),
            int((c_df["night_orders"] >= 1).sum()),
        ),
        "night_orders_per_user": _welch_ci_and_tests(t_df["night_orders"].to_numpy(), c_df["night_orders"].to_numpy()),
        "day_orders_per_user": _welch_ci_and_tests(t_df["day_orders"].to_numpy(), c_df["day_orders"].to_numpy()),
        "total_orders_per_user": _welch_ci_and_tests(t_df["total_orders"].to_numpy(), c_df["total_orders"].to_numpy()),
        "night_gmv_per_user": _welch_ci_and_tests(t_df["night_gmv"].to_numpy(), c_df["night_gmv"].to_numpy()),
        "total_gmv_per_user": _welch_ci_and_tests(t_df["total_gmv"].to_numpy(), c_df["total_gmv"].to_numpy()),
        "night_var_cm_per_user": _welch_ci_and_tests(t_df["night_var_cm"].to_numpy(), c_df["night_var_cm"].to_numpy()),
        "night_full_cm_per_user": _welch_ci_and_tests(t_df["night_full_cm"].to_numpy(), c_df["night_full_cm"].to_numpy()),
        "total_var_cm_per_user": _welch_ci_and_tests(t_df["total_var_cm"].to_numpy(), c_df["total_var_cm"].to_numpy()),
        "total_full_cm_per_user": _welch_ci_and_tests(t_df["total_full_cm"].to_numpy(), c_df["total_full_cm"].to_numpy()),
    }

    # Order-level & User-clustered AOV / CM per order checks
    pn_t = post_night[post_night["experiment_group"] == "free_delivery"]
    pn_c = post_night[post_night["experiment_group"] == "control"]
    pa_t = post[post["experiment_group"] == "free_delivery"]
    pa_c = post[post["experiment_group"] == "control"]

    # Customer-mean AOV among converters (avoids repeat-order correlation)
    t_conv = t_df[t_df["night_orders"] > 0]
    c_conv = c_df[c_df["night_orders"] > 0]
    tests_summary["night_orders_per_converter"] = _welch_ci_and_tests(
        t_conv["night_orders"].to_numpy(), c_conv["night_orders"].to_numpy()
    )
    tests_summary["night_aov_order_level"] = _welch_ci_and_tests(pn_t["gmv"].to_numpy(), pn_c["gmv"].to_numpy())
    tests_summary["night_aov_user_mean"] = _welch_ci_and_tests(
        (t_conv["night_gmv"] / t_conv["night_orders"]).to_numpy(),
        (c_conv["night_gmv"] / c_conv["night_orders"]).to_numpy(),
    )
    tests_summary["overall_aov_order_level"] = _welch_ci_and_tests(pa_t["gmv"].to_numpy(), pa_c["gmv"].to_numpy())
    tests_summary["night_cm_per_order"] = _welch_ci_and_tests(
        pn_t["contribution_margin"].to_numpy(), pn_c["contribution_margin"].to_numpy()
    )
    tests_summary["night_var_cm_per_order"] = _welch_ci_and_tests(
        pn_t["variable_cm"].to_numpy(), pn_c["variable_cm"].to_numpy()
    )
    tests_summary["overall_cm_per_order"] = _welch_ci_and_tests(
        pa_t["contribution_margin"].to_numpy(), pa_c["contribution_margin"].to_numpy()
    )

    # 3. Weekly Novelty-Effect Analysis (Weeks 9-16)
    weekly_rows = []
    for wk in range(9, 17):
        wk_n = post_night[post_night["week_number"] == wk]
        wk_user = (
            users[["customer_id", "experiment_group"]]
            .merge(
                wk_n.groupby("customer_id", as_index=False).agg(
                    wk_night_orders=("order_id", "count"),
                    wk_night_gmv=("gmv", "sum"),
                    wk_night_var_cm=("variable_cm", "sum"),
                    wk_night_full_cm=("contribution_margin", "sum"),
                ),
                on="customer_id",
                how="left",
            )
            .fillna(0.0)
        )
        wt = wk_user[wk_user["experiment_group"] == "free_delivery"]
        wc = wk_user[wk_user["experiment_group"] == "control"]
        res_ord = _welch_ci_and_tests(wt["wk_night_orders"].to_numpy(), wc["wk_night_orders"].to_numpy())
        res_conv = _proportion_z_test(
            int((wt["wk_night_orders"] >= 1).sum()), len(wt),
            int((wc["wk_night_orders"] >= 1).sum()), len(wc),
        )
        res_vcm = _welch_ci_and_tests(wt["wk_night_var_cm"].to_numpy(), wc["wk_night_var_cm"].to_numpy())
        weekly_rows.append({
            "week_number": wk,
            "week_since_launch": wk - 8,
            "free_delivery_orders": int(wt["wk_night_orders"].sum()),
            "control_orders": int(wc["wk_night_orders"].sum()),
            "free_delivery_orders_per_user": res_ord["free_delivery_mean"],
            "control_orders_per_user": res_ord["control_mean"],
            "abs_lift_orders_per_user": res_ord["abs_diff"],
            "pct_lift_orders_per_user": res_ord["rel_lift_pct"],
            "ci_95_low": res_ord["ci_95_low"],
            "ci_95_high": res_ord["ci_95_high"],
            "p_value_welch": res_ord["p_value_welch"],
            "free_delivery_conv_rate": res_conv["free_delivery_rate"],
            "control_conv_rate": res_conv["control_rate"],
            "conv_pct_lift": res_conv["rel_lift_pct"],
            "var_cm_diff_per_user": res_vcm["abs_diff"],
            "var_cm_p_value": res_vcm["p_value_welch"],
        })

    weekly_df = pd.DataFrame(weekly_rows)
    # Test linear time trend of weekly absolute & relative lift (OLS slope over weeks 1..8)
    slope_abs, intercept_abs, r_abs, p_trend_abs, se_abs = stats.linregress(
        weekly_df["week_since_launch"], weekly_df["abs_lift_orders_per_user"]
    )
    slope_pct, intercept_pct, r_pct, p_trend_pct, se_pct = stats.linregress(
        weekly_df["week_since_launch"], weekly_df["pct_lift_orders_per_user"]
    )

    # 4. City-level Heterogeneous Treatment Effects
    city_rows = []
    for city, grp in itt.groupby("city"):
        gt = grp[grp["experiment_group"] == "free_delivery"]
        gc = grp[grp["experiment_group"] == "control"]
        r_n = _welch_ci_and_tests(gt["night_orders"].to_numpy(), gc["night_orders"].to_numpy())
        r_v = _welch_ci_and_tests(gt["night_var_cm"].to_numpy(), gc["night_var_cm"].to_numpy())
        city_rows.append({
            "city": city,
            "free_delivery_users": len(gt),
            "control_users": len(gc),
            "free_delivery_night_orders_per_user": r_n["free_delivery_mean"],
            "control_night_orders_per_user": r_n["control_mean"],
            "abs_lift": r_n["abs_diff"],
            "pct_lift": r_n["rel_lift_pct"],
            "p_value": r_n["p_value_welch"],
            "night_var_cm_diff_per_user": r_v["abs_diff"],
            "night_var_cm_p_value": r_v["p_value_welch"],
        })

    # Merge pre-launch covariates into ITT table for covariate-adjusted OLS (HC3 robust SE)
    itt = itt.merge(
        pre_full[["customer_id", "pre_orders", "pre_gmv", "pre_active"]],
        on="customer_id",
        how="left",
    )
    itt["treat"] = (itt["experiment_group"] == "free_delivery").astype(int)

    ols_night_orders = smf.ols(
        "night_orders ~ treat + pre_orders + pre_active + tenure_days_at_launch + C(city)",
        data=itt,
    ).fit(cov_type="HC3")
    ols_night_var_cm = smf.ols(
        "night_var_cm ~ treat + pre_orders + pre_active + tenure_days_at_launch + C(city)",
        data=itt,
    ).fit(cov_type="HC3")
    ols_total_var_cm = smf.ols(
        "total_var_cm ~ treat + pre_orders + pre_active + tenure_days_at_launch + C(city)",
        data=itt,
    ).fit(cov_type="HC3")

    covariate_adjusted_ols = {
        "night_orders_per_user": {
            "coef_treat": float(ols_night_orders.params["treat"]),
            "se_hc3": float(ols_night_orders.bse["treat"]),
            "p_value": float(ols_night_orders.pvalues["treat"]),
            "ci_95_low": float(ols_night_orders.conf_int().loc["treat", 0]),
            "ci_95_high": float(ols_night_orders.conf_int().loc["treat", 1]),
        },
        "night_var_cm_per_user": {
            "coef_treat": float(ols_night_var_cm.params["treat"]),
            "se_hc3": float(ols_night_var_cm.bse["treat"]),
            "p_value": float(ols_night_var_cm.pvalues["treat"]),
            "ci_95_low": float(ols_night_var_cm.conf_int().loc["treat", 0]),
            "ci_95_high": float(ols_night_var_cm.conf_int().loc["treat", 1]),
        },
        "total_var_cm_per_user": {
            "coef_treat": float(ols_total_var_cm.params["treat"]),
            "se_hc3": float(ols_total_var_cm.bse["treat"]),
            "p_value": float(ols_total_var_cm.pvalues["treat"]),
            "ci_95_low": float(ols_total_var_cm.conf_int().loc["treat", 0]),
            "ci_95_high": float(ols_total_var_cm.conf_int().loc["treat", 1]),
        },
    }

    output = {
        "randomization_audit": {
            "total_assigned_users": n_users,
            "unique_assigned_users": n_unique_users,
            "missing_assignments": n_missing_arm,
            "free_delivery_users": n_treat,
            "control_users": n_ctrl,
            "free_delivery_share_pct": 100.0 * n_treat / n_users,
            "srm_binom_p_value": float(srm_test.pvalue),
            "city_balance_chi2": float(chi2_city),
            "city_balance_p_value": float(p_city),
            "city_crosstab": city_ct.to_dict(),
            "tenure_days_balance": tenure_bal,
            "pre_launch_orders_balance": pre_orders_bal,
            "pre_launch_gmv_balance": pre_gmv_bal,
            "pre_launch_active_rate_balance": pre_active_bal,
            "delivery_fee_compliance_crosstab": {str(k): {str(kk): int(vv) for kk, vv in v.items()} for k, v in compliance_ct.items()},
        },
        "itt_tests": tests_summary,
        "covariate_adjusted_ols": covariate_adjusted_ols,
        "weekly_novelty": weekly_rows,
        "novelty_trend_regression": {
            "abs_lift_slope_per_week": float(slope_abs),
            "abs_lift_trend_p_value": float(p_trend_abs),
            "pct_lift_slope_per_week": float(slope_pct),
            "pct_lift_trend_p_value": float(p_trend_pct),
            "pct_lift_r2": float(r_pct ** 2),
        },
        "city_heterogeneity": city_rows,
    }

    with open(PROCESSED_DIR / "m4_experiment_results.json", "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    itt.to_parquet(PROCESSED_DIR / "experiment_user_itt.parquet", index=False, compression="zstd")
    return output


if __name__ == "__main__":
    res = run_experiment_analysis()
    print("=== RANDOMIZATION & COVARIATE BALANCE ===")
    print(json.dumps(res["randomization_audit"], indent=2))
    print("\n=== ITT STATISTICAL TESTS ===")
    for k, v in res["itt_tests"].items():
        print(f"{k}: {v}")
    print("\n=== WEEKLY NOVELTY EFFECT ===")
    print(pd.DataFrame(res["weekly_novelty"]).round(4).to_string())
    print("\n=== NOVELTY TREND REGRESSION ===")
    print(res["novelty_trend_regression"])
    print("\n=== CITY HETEROGENEITY ===")
    print(pd.DataFrame(res["city_heterogeneity"]).round(4).to_string())
