"""Bonus Analyses A (Cross-Day Habit) and B (4-Week Night Demand Forecast)."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from src.config import PROCESSED_DIR


def run_cross_day_habit_analysis(orders: pd.DataFrame, users: pd.DataFrame) -> dict[str, Any]:
    """Bonus A: Compare daytime ordering between night adopters and matched non-night users."""
    pre = orders[~orders["since_launch"]]
    post = orders[orders["since_launch"]]

    pre_u = (
        pre.groupby("customer_id", as_index=False)
        .agg(pre_day_orders=("order_id", "count"), pre_day_gmv=("gmv", "sum"))
    )
    post_day_u = (
        post[~post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(post_day_orders=("order_id", "count"), post_day_gmv=("gmv", "sum"))
    )
    post_night_u = (
        post[post["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(post_night_orders=("order_id", "count"), post_night_gmv=("gmv", "sum"))
    )

    panel = (
        users[["customer_id", "city", "experiment_group"]]
        .merge(pre_u, on="customer_id", how="left")
        .merge(post_day_u, on="customer_id", how="left")
        .merge(post_night_u, on="customer_id", how="left")
        .fillna(0.0)
    )
    panel["is_night_adopter"] = (panel["post_night_orders"] >= 1).astype(int)
    panel["day_orders_change"] = panel["post_day_orders"] - panel["pre_day_orders"]

    # 1. Raw unadjusted comparison (correlational)
    na = panel[panel["is_night_adopter"] == 1]
    nna = panel[panel["is_night_adopter"] == 0]
    t_raw, p_raw = stats.ttest_ind(na["post_day_orders"], nna["post_day_orders"], equal_var=False)
    t_pre, p_pre = stats.ttest_ind(na["pre_day_orders"], nna["pre_day_orders"], equal_var=False)
    t_did_raw, p_did_raw = stats.ttest_ind(na["day_orders_change"], nna["day_orders_change"], equal_var=False)

    # 2. Exact cell-matched comparison stratified by (city, exact pre_day_orders bucket)
    panel["pre_bucket"] = np.where(panel["pre_day_orders"] >= 10, "10+", panel["pre_day_orders"].astype(int).astype(str))
    strata_rows = []
    for (city, pb), grp in panel.groupby(["city", "pre_bucket"]):
        g1 = grp[grp["is_night_adopter"] == 1]
        g0 = grp[grp["is_night_adopter"] == 0]
        if len(g1) >= 5 and len(g0) >= 5:
            strata_rows.append({
                "n_night": len(g1),
                "n_non_night": len(g0),
                "pre_mean_night": float(g1["pre_day_orders"].mean()),
                "pre_mean_non": float(g0["pre_day_orders"].mean()),
                "post_day_night": float(g1["post_day_orders"].mean()),
                "post_day_non": float(g0["post_day_orders"].mean()),
                "did_diff": float(g1["day_orders_change"].mean() - g0["day_orders_change"].mean()),
                "post_diff": float(g1["post_day_orders"].mean() - g0["post_day_orders"].mean()),
                "var_diff": float(g1["post_day_orders"].var(ddof=1) / len(g1) + g0["post_day_orders"].var(ddof=1) / len(g0)),
            })
    sdf = pd.DataFrame(strata_rows)
    weights = sdf["n_night"] / sdf["n_night"].sum()
    matched_post_night = float((weights * sdf["post_day_night"]).sum())
    matched_post_non = float((weights * sdf["post_day_non"]).sum())
    matched_diff = float((weights * sdf["post_diff"]).sum())
    matched_se = float(np.sqrt(((weights ** 2) * sdf["var_diff"]).sum()))
    matched_z = matched_diff / matched_se
    matched_p = float(2.0 * (1.0 - stats.norm.cdf(abs(matched_z))))
    matched_did = float((weights * sdf["did_diff"]).sum())

    # Breakdown by night frequency tier (0, 1, 2-3, 4+ night orders) controlling for pre_day_orders
    panel["night_tier"] = pd.cut(
        panel["post_night_orders"],
        bins=[-0.1, 0.5, 1.5, 3.5, 1000],
        labels=["0 Night Orders", "1 Night Order", "2-3 Night Orders", "4+ Night Orders"],
    )
    tier_summary = (
        panel.groupby("night_tier", observed=False)
        .agg(
            users=("customer_id", "count"),
            pre_day_orders_mean=("pre_day_orders", "mean"),
            post_day_orders_mean=("post_day_orders", "mean"),
            day_orders_change=("day_orders_change", "mean"),
            post_day_gmv_mean=("post_day_gmv", "mean"),
        )
        .reset_index()
        .to_dict(orient="records")
    )

    return {
        "n_night_adopters": int(len(na)),
        "n_non_night_users": int(len(nna)),
        "unadjusted": {
            "pre_day_orders_night_adopters": float(na["pre_day_orders"].mean()),
            "pre_day_orders_non_night": float(nna["pre_day_orders"].mean()),
            "pre_diff_p_value": float(p_pre),
            "post_day_orders_night_adopters": float(na["post_day_orders"].mean()),
            "post_day_orders_non_night": float(nna["post_day_orders"].mean()),
            "post_diff": float(na["post_day_orders"].mean() - nna["post_day_orders"].mean()),
            "post_diff_p_value": float(p_raw),
            "did_raw_diff": float(na["day_orders_change"].mean() - nna["day_orders_change"].mean()),
            "did_raw_p_value": float(p_did_raw),
        },
        "matched_city_pre_stratum": {
            "matched_users_covered": int(sdf["n_night"].sum()),
            "matched_post_day_night_adopters": matched_post_night,
            "matched_post_day_non_night": matched_post_non,
            "matched_post_diff": matched_diff,
            "matched_post_se": matched_se,
            "matched_post_p_value": matched_p,
            "matched_did_diff": matched_did,
        },
        "tier_breakdown": tier_summary,
    }


def run_night_demand_forecast(orders: pd.DataFrame) -> dict[str, Any]:
    """Bonus B: Daily/Weekly 4-week night demand forecast (Weeks 17-20) with model comparison."""
    night = orders[orders["since_launch"] & orders["is_night"]].copy()
    daily = (
        night.groupby("order_date_ist", as_index=False)
        .agg(night_orders=("order_id", "count"), night_net_gmv=("net_gmv", "sum"))
        .sort_values("order_date_ist")
    )
    daily["date"] = pd.to_datetime(daily["order_date_ist"])
    daily["dow"] = daily["date"].dt.day_name()
    daily["dow_num"] = daily["date"].dt.day_of_week
    daily["week_number"] = ((daily["date"] - pd.Timestamp("2026-09-28")).dt.days // 7) + 9
    daily["t"] = np.arange(len(daily), dtype=float)

    weekly = (
        daily.groupby("week_number", as_index=False)
        .agg(night_orders=("night_orders", "sum"), night_net_gmv=("night_net_gmv", "sum"))
        .sort_values("week_number")
    )

    # Check trend and day-of-week seasonality on the 56 daily observations
    slope_d, intercept_d, r_d, p_trend_d, _ = stats.linregress(daily["t"], daily["night_orders"])
    dow_means = daily.groupby("dow_num").agg(dow=("dow", "first"), mean_orders=("night_orders", "mean")).sort_index()
    f_dow, p_dow = stats.f_oneway(*[g["night_orders"].to_numpy() for _, g in daily.groupby("dow_num")])

    # Out-of-sample validation on final 14 days (Weeks 15-16) trained on first 42 days (Weeks 9-14)
    y = daily["night_orders"].to_numpy(dtype=float)
    y_train, y_test = y[:42], y[42:]

    def _mae_rmse(pred: np.ndarray, actual: np.ndarray) -> tuple[float, float, float]:
        err = actual - pred
        mae = float(np.mean(np.abs(err)))
        rmse = float(np.sqrt(np.mean(err ** 2)))
        mape = float(np.mean(np.abs(err) / actual) * 100.0)
        return mae, rmse, mape

    # Baseline 1: Seasonal Naive (repeat Week 14 daily values)
    pred_snaive = np.tile(y_train[-7:], 2)
    # Baseline 2: 14-day Rolling Mean
    pred_ma14 = np.full(14, float(np.mean(y_train[-14:])))
    # Baseline 3: Linear Trend + Day-of-Week Seasonality OLS
    X_train = pd.get_dummies(daily.iloc[:42]["dow_num"], drop_first=True, dtype=float)
    X_train["t"] = daily.iloc[:42]["t"].to_numpy()
    X_train["const"] = 1.0
    X_test = pd.get_dummies(daily.iloc[42:]["dow_num"], drop_first=True, dtype=float)
    X_test["t"] = daily.iloc[42:]["t"].to_numpy()
    X_test["const"] = 1.0
    X_test = X_test[X_train.columns]
    beta, *_ = np.linalg.lstsq(X_train.to_numpy(), y_train, rcond=None)
    pred_ols = X_test.to_numpy() @ beta
    # Baseline 4: Holt-Winters Exponential Smoothing (additive trend, additive 7-day season)
    hw_fit_cv = ExponentialSmoothing(y_train, trend="add", seasonal="add", seasonal_periods=7, damped_trend=True).fit()
    pred_hw = hw_fit_cv.forecast(14)

    cv_scores = []
    for name, p in [
        ("Seasonal Naive (Last Week)", pred_snaive),
        ("14-Day Moving Average", pred_ma14),
        ("Damped Holt-Winters (Add Trend + 7d Season)", pred_hw),
        ("Linear Trend + Day-of-Week OLS", pred_ols),
    ]:
        mae, rmse, mape = _mae_rmse(p, y_test)
        cv_scores.append({"model": name, "holdout_14d_mae": mae, "holdout_14d_rmse": rmse, "holdout_14d_mape_pct": mape})

    # Fit full 56-day OLS + DOW model and full Holt-Winters for 28-day (Weeks 17-20) forecast
    X_full = pd.get_dummies(daily["dow_num"], drop_first=True, dtype=float)
    X_full["t"] = daily["t"].to_numpy()
    X_full["const"] = 1.0
    beta_full, *_ = np.linalg.lstsq(X_full.to_numpy(), y, rcond=None)
    resid = y - (X_full.to_numpy() @ beta_full)
    sigma_hat = float(np.sqrt(np.sum(resid ** 2) / (len(y) - X_full.shape[1])))

    future_dates = pd.date_range("2026-11-23", "2026-12-20", freq="D")
    fut_df = pd.DataFrame({
        "date": future_dates,
        "order_date_ist": future_dates.strftime("%Y-%m-%d"),
        "dow": future_dates.day_name(),
        "dow_num": future_dates.day_of_week,
        "t": np.arange(56, 84, dtype=float),
        "week_number": ((future_dates - pd.Timestamp("2026-09-28")).days // 7) + 9,
    })
    X_fut = pd.get_dummies(fut_df["dow_num"], drop_first=True, dtype=float)
    X_fut["t"] = fut_df["t"].to_numpy()
    X_fut["const"] = 1.0
    X_fut = X_fut[X_full.columns]

    # Exact OLS forecast variance: sigma^2 * (1 + x^T (X^T X)^-1 x)
    XtX_inv = np.linalg.inv(X_full.to_numpy().T @ X_full.to_numpy())
    fut_mean_ols = X_fut.to_numpy() @ beta_full
    se_pred = np.array([
        sigma_hat * np.sqrt(1.0 + float(x @ XtX_inv @ x))
        for x in X_fut.to_numpy()
    ])
    t_crit_95 = float(stats.t.ppf(0.975, df=len(y) - X_full.shape[1]))
    t_crit_80 = float(stats.t.ppf(0.90, df=len(y) - X_full.shape[1]))

    fut_df["pred_ols"] = fut_mean_ols
    fut_df["ci80_low"] = fut_mean_ols - t_crit_80 * se_pred
    fut_df["ci80_high"] = fut_mean_ols + t_crit_80 * se_pred
    fut_df["ci95_low"] = fut_mean_ols - t_crit_95 * se_pred
    fut_df["ci95_high"] = fut_mean_ols + t_crit_95 * se_pred
    fut_df["pred_var_ols"] = se_pred ** 2

    hw_full = ExponentialSmoothing(y, trend="add", seasonal="add", seasonal_periods=7, damped_trend=True).fit()
    fut_df["pred_hw_damped"] = hw_full.forecast(28)

    # Simulate 2,000 trajectories from fitted Holt-Winters model for calibrated 80% & 95% PIs
    np.random.seed(42)
    hw_sims = hw_full.simulate(28, repetitions=2000, error="add")  # shape (28, 2000)
    fut_df["hw_ci80_low"] = np.percentile(hw_sims, 10, axis=1)
    fut_df["hw_ci80_high"] = np.percentile(hw_sims, 90, axis=1)
    fut_df["hw_ci95_low"] = np.percentile(hw_sims, 2.5, axis=1)
    fut_df["hw_ci95_high"] = np.percentile(hw_sims, 97.5, axis=1)

    # Aggregate weekly predictions for both Damped Holt-Winters (Primary) and Linear OLS
    weekly_fc = []
    for wk_idx, (wk, grp) in enumerate(fut_df.groupby("week_number")):
        row_slice = slice(wk_idx * 7, (wk_idx + 1) * 7)
        wk_hw_sims = hw_sims[row_slice, :].sum(axis=0)
        wk_mean = float(grp["pred_ols"].sum())
        wk_se = float(np.sqrt(grp["pred_var_ols"].sum()))
        weekly_fc.append({
            "week_number": int(wk),
            "start_date": grp["order_date_ist"].min(),
            "end_date": grp["order_date_ist"].max(),
            "hw_damped_forecast_orders": float(grp["pred_hw_damped"].sum()),
            "hw_ci80_low": float(np.percentile(wk_hw_sims, 10)),
            "hw_ci80_high": float(np.percentile(wk_hw_sims, 90)),
            "hw_ci95_low": float(np.percentile(wk_hw_sims, 2.5)),
            "hw_ci95_high": float(np.percentile(wk_hw_sims, 97.5)),
            "ols_forecast_orders": wk_mean,
            "ci80_low": wk_mean - t_crit_80 * wk_se,
            "ci80_high": wk_mean + t_crit_80 * wk_se,
            "ci95_low": wk_mean - t_crit_95 * wk_se,
            "ci95_high": wk_mean + t_crit_95 * wk_se,
        })

    return {
        "historical_daily": daily[["order_date_ist", "week_number", "dow", "night_orders"]].to_dict(orient="records"),
        "historical_weekly": weekly.to_dict(orient="records"),
        "diagnostics": {
            "daily_linear_slope": float(slope_d),
            "daily_trend_p_value": float(p_trend_d),
            "dow_anova_f": float(f_dow),
            "dow_anova_p_value": float(p_dow),
            "dow_means": dow_means.to_dict(orient="records"),
        },
        "cv_model_comparison": cv_scores,
        "weekly_forecast_w17_w20": weekly_fc,
        "daily_forecast_w17_w20": fut_df[
            [
                "order_date_ist", "week_number", "dow", "pred_hw_damped",
                "hw_ci80_low", "hw_ci80_high", "hw_ci95_low", "hw_ci95_high",
                "pred_ols", "ci80_low", "ci80_high", "ci95_low", "ci95_high",
            ]
        ].to_dict(orient="records"),
    }


def run_all_bonuses() -> dict[str, Any]:
    orders = pd.read_parquet(PROCESSED_DIR / "order_unit_economics.parquet")
    users = pd.read_parquet(PROCESSED_DIR / "customers_experiment.parquet")
    habit = run_cross_day_habit_analysis(orders, users)
    forecast = run_night_demand_forecast(orders)
    out = {"cross_day_habit": habit, "night_demand_forecast": forecast}
    with open(PROCESSED_DIR / "bonus_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)
    return out


if __name__ == "__main__":
    res = run_all_bonuses()
    print("=== BONUS A: CROSS-DAY HABIT ===")
    print(json.dumps(res["cross_day_habit"], indent=2))
    print("\n=== BONUS B: FORECAST DIAGNOSTICS & CV ===")
    print(json.dumps(res["night_demand_forecast"]["diagnostics"], indent=2))
    print(pd.DataFrame(res["night_demand_forecast"]["cv_model_comparison"]).round(3).to_string())
    print("\n=== BONUS B: WEEKLY FORECAST W17-W20 ===")
    print(pd.DataFrame(res["night_demand_forecast"]["weekly_forecast_w17_w20"]).round(1).to_string())
