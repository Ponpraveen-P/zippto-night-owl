"""Validated data loader, filter engine, and KPI calculator for Streamlit dashboard."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DASHBOARD_DATA_DIR = PROJECT_ROOT / "data" / "dashboard"

HOUR_BAND_ORDER = [
    "Night (00-04)",
    "Early Morning (04-06)",
    "Morning (06-12)",
    "Afternoon (12-17)",
    "Evening Peak (17-22)",
    "Late Evening (22-24)",
]


@dataclass(frozen=True)
class FilterState:
    cities: tuple[str, ...]
    stores: tuple[str, ...]
    weeks: tuple[int, ...]
    day_night: tuple[str, ...]
    hour_bands: tuple[str, ...]
    experiment_groups: tuple[str, ...]


def load_dashboard_bundle() -> dict[str, Any]:
    """Load compact pre-verified cubes and summary JSON files."""
    order_cube = pd.read_parquet(DASHBOARD_DATA_DIR / "order_cube.parquet")
    night_cust = pd.read_parquet(DASHBOARD_DATA_DIR / "night_customer_cube.parquet")
    store_nights = pd.read_parquet(DASHBOARD_DATA_DIR / "store_nights.parquet")
    exp_city_users = pd.read_parquet(DASHBOARD_DATA_DIR / "exp_city_users.parquet")
    exp_city_weekly = pd.read_parquet(DASHBOARD_DATA_DIR / "exp_city_weekly.parquet")

    with open(DASHBOARD_DATA_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        cleaning_audit = json.load(f)
    with open(DASHBOARD_DATA_DIR / "m2_m3_results.json", "r", encoding="utf-8") as f:
        m2_m3 = json.load(f)
    with open(DASHBOARD_DATA_DIR / "m4_experiment_results.json", "r", encoding="utf-8") as f:
        m4_exp = json.load(f)
    bonus_path = DASHBOARD_DATA_DIR / "bonus_results.json"
    bonus = {}
    if bonus_path.exists():
        with open(bonus_path, "r", encoding="utf-8") as f:
            bonus = json.load(f)

    return {
        "order_cube": order_cube,
        "night_cust": night_cust,
        "store_nights": store_nights,
        "exp_city_users": exp_city_users,
        "exp_city_weekly": exp_city_weekly,
        "cleaning_audit": cleaning_audit,
        "m2_m3": m2_m3,
        "m4_exp": m4_exp,
        "bonus": bonus,
    }


def apply_order_filters(order_cube: pd.DataFrame, fs: FilterState) -> pd.DataFrame:
    """Filter order_cube cleanly across all 6 dashboard dimensions."""
    mask = (
        order_cube["city"].isin(fs.cities)
        & order_cube["store_id"].isin(fs.stores)
        & order_cube["week_number"].isin(fs.weeks)
        & order_cube["day_night"].isin(fs.day_night)
        & order_cube["hour_band"].isin(fs.hour_bands)
        & order_cube["experiment_group"].isin(fs.experiment_groups)
    )
    return order_cube.loc[mask].copy()


def apply_store_night_filters(store_nights: pd.DataFrame, fs: FilterState) -> pd.DataFrame:
    """Filter the full calendar spine of night-enabled store-nights."""
    if "Night" not in fs.day_night or "Night (00-04)" not in fs.hour_bands:
        return store_nights.iloc[0:0].copy()
    mask = (
        store_nights["city"].isin(fs.cities)
        & store_nights["store_id"].isin(fs.stores)
        & store_nights["week_number"].isin(fs.weeks)
    )
    return store_nights.loc[mask].copy()


def _use_full_calendar_store_cost(fs: FilterState) -> bool:
    """Use calendar-spine fixed cost when not slicing inside a single store-night."""
    return (
        len(fs.experiment_groups) == 2
        and "Night" in fs.day_night
        and "Night (00-04)" in fs.hour_bands
    )


def compute_kpis(
    filtered_orders: pd.DataFrame,
    filtered_store_nights: pd.DataFrame,
    night_cust: pd.DataFrame,
    fs: FilterState,
) -> dict[str, Any]:
    """Compute all 8 mandatory KPIs with exact SQL-consistent denominators."""
    total_orders = int(filtered_orders["orders"].sum())
    if total_orders == 0:
        return {
            "total_orders": 0,
            "night_orders": 0,
            "day_orders": 0,
            "gross_gmv": 0.0,
            "net_gmv": 0.0,
            "refund_amount": 0.0,
            "aov": 0.0,
            "night_aov": None,
            "day_aov": None,
            "cm_per_order": 0.0,
            "cm_total": 0.0,
            "night_cm_per_order": None,
            "day_cm_per_order": None,
            "night_share_pct": 0.0,
            "night_repeat_rate_pct": None,
            "night_users_1plus": 0,
            "night_users_2plus": 0,
            "on_time_pct": 0.0,
            "night_ontime_pct": None,
            "day_ontime_pct": None,
            "refund_rate_pct": 0.0,
            "night_refund_pct": None,
            "day_refund_pct": None,
        }

    gross_gmv = float(filtered_orders["gross_gmv"].sum())
    refund_amount = float(filtered_orders["refund_amount"].sum())
    net_gmv = float(filtered_orders["net_gmv"].sum())
    on_time_orders = int(filtered_orders["on_time_orders"].sum())

    night_mask = filtered_orders["is_night"]
    night_orders = int(filtered_orders.loc[night_mask, "orders"].sum())
    day_orders = total_orders - night_orders

    night_aov = (
        float(filtered_orders.loc[night_mask, "gross_gmv"].sum()) / night_orders if night_orders > 0 else None
    )
    day_aov = (
        float(filtered_orders.loc[~night_mask, "gross_gmv"].sum()) / day_orders if day_orders > 0 else None
    )
    night_ontime_pct = (
        100.0 * float(filtered_orders.loc[night_mask, "on_time_orders"].sum()) / night_orders
        if night_orders > 0
        else None
    )
    day_ontime_pct = (
        100.0 * float(filtered_orders.loc[~night_mask, "on_time_orders"].sum()) / day_orders
        if day_orders > 0
        else None
    )
    night_gross = float(filtered_orders.loc[night_mask, "gross_gmv"].sum())
    day_gross = float(filtered_orders.loc[~night_mask, "gross_gmv"].sum())
    night_refund_pct = (
        100.0 * float(filtered_orders.loc[night_mask, "refund_amount"].sum()) / night_gross
        if night_gross > 0
        else None
    )
    day_refund_pct = (
        100.0 * float(filtered_orders.loc[~night_mask, "refund_amount"].sum()) / day_gross
        if day_gross > 0
        else None
    )

    use_spine = _use_full_calendar_store_cost(fs)
    var_cm_total = float(filtered_orders["variable_cm"].sum())
    if use_spine:
        fixed_store_cost = float(filtered_store_nights["fixed_store_cost"].sum())
        cm_total = var_cm_total - fixed_store_cost
    else:
        fixed_store_cost = float(filtered_orders["store_costs_allocated"].sum())
        cm_total = float(filtered_orders["contribution_margin"].sum())

    night_cm_per_order = None
    if night_orders > 0:
        night_var_cm = float(filtered_orders.loc[night_mask, "variable_cm"].sum())
        night_store = fixed_store_cost if use_spine else float(filtered_orders.loc[night_mask, "store_costs_allocated"].sum())
        night_cm_per_order = (night_var_cm - night_store) / night_orders

    day_cm_per_order = None
    if day_orders > 0:
        day_cm_per_order = float(filtered_orders.loc[~night_mask, "variable_cm"].sum()) / day_orders

    # Dynamic filtered Night Repeat Rate (>=2 night orders among >=1 night-order customers post-launch)
    nc_mask = (
        night_cust["city"].isin(fs.cities)
        & night_cust["store_id"].isin(fs.stores)
        & night_cust["week_number"].isin(fs.weeks)
        & night_cust["hour_band"].isin(fs.hour_bands)
        & night_cust["experiment_group"].isin(fs.experiment_groups)
    )
    if "Night" in fs.day_night:
        nc_sub = night_cust.loc[nc_mask]
    else:
        nc_sub = night_cust.iloc[0:0]

    if len(nc_sub) > 0:
        cust_totals = nc_sub.groupby("cust_num")["night_orders"].sum()
        n_1plus = int(len(cust_totals))
        n_2plus = int((cust_totals >= 2).sum())
        repeat_pct = 100.0 * n_2plus / n_1plus if n_1plus > 0 else None
    else:
        n_1plus, n_2plus, repeat_pct = 0, 0, None

    return {
        "total_orders": total_orders,
        "night_orders": night_orders,
        "day_orders": day_orders,
        "gross_gmv": gross_gmv,
        "net_gmv": net_gmv,
        "refund_amount": refund_amount,
        "aov": gross_gmv / total_orders,
        "night_aov": night_aov,
        "day_aov": day_aov,
        "cm_per_order": cm_total / total_orders,
        "cm_total": cm_total,
        "night_cm_per_order": night_cm_per_order,
        "day_cm_per_order": day_cm_per_order,
        "night_share_pct": 100.0 * night_orders / total_orders,
        "night_repeat_rate_pct": repeat_pct,
        "night_users_1plus": n_1plus,
        "night_users_2plus": n_2plus,
        "on_time_pct": 100.0 * on_time_orders / total_orders,
        "night_ontime_pct": night_ontime_pct,
        "day_ontime_pct": day_ontime_pct,
        "refund_rate_pct": (100.0 * refund_amount / gross_gmv) if gross_gmv > 0 else 0.0,
        "night_refund_pct": night_refund_pct,
        "day_refund_pct": day_refund_pct,
    }


def build_filtered_aggregates(
    filtered_orders: pd.DataFrame,
    filtered_store_nights: pd.DataFrame,
    night_cust: pd.DataFrame,
    exp_city_users: pd.DataFrame,
    exp_city_weekly: pd.DataFrame,
    fs: FilterState,
) -> dict[str, pd.DataFrame]:
    """Build exact aggregated frames powering all 12 dashboard visualizations."""
    use_spine = _use_full_calendar_store_cost(fs)

    # 1. Night vs Day comparison
    nd = (
        filtered_orders.groupby("day_night", as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            delivered_minutes_sum=("delivered_minutes_sum", "sum"),
            refunded_orders=("refunded_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            discounts=("discounts", "sum"),
            delivery_fees=("delivery_fees", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_costs=("rider_costs", "sum"),
            packaging_costs=("packaging_costs", "sum"),
            store_costs_allocated=("store_costs_allocated", "sum"),
            variable_cm=("variable_cm", "sum"),
        )
    )
    if len(nd) > 0:
        if use_spine:
            night_fixed = float(filtered_store_nights["fixed_store_cost"].sum())
            nd["store_costs"] = np.where(nd["day_night"] == "Night", night_fixed, 0.0)
        else:
            nd["store_costs"] = nd["store_costs_allocated"]
        nd["cm_total"] = nd["variable_cm"] - nd["store_costs"]
        nd["cm_per_order"] = nd["cm_total"] / nd["orders"]
        nd["var_cm_per_order"] = nd["variable_cm"] / nd["orders"]
        nd["aov"] = nd["gross_gmv"] / nd["orders"]
        nd["on_time_pct"] = 100.0 * nd["on_time_orders"] / nd["orders"]
        nd["avg_delivery_min"] = nd["delivered_minutes_sum"] / nd["orders"]
        nd["refund_rate_pct"] = 100.0 * nd["refund_amount"] / nd["gross_gmv"]

    # 2. City overall & ranked Net GMV + Night/Day city CM
    city_all = (
        filtered_orders.groupby("city", as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            variable_cm=("variable_cm", "sum"),
            store_costs_allocated=("store_costs_allocated", "sum"),
        )
    )
    if len(city_all) > 0:
        if use_spine:
            sn_city = filtered_store_nights.groupby("city", as_index=False)["fixed_store_cost"].sum()
            city_all = city_all.merge(sn_city, on="city", how="left")
            city_all["store_costs"] = city_all["fixed_store_cost"].fillna(0.0)
        else:
            city_all["store_costs"] = city_all["store_costs_allocated"]
        city_all["cm_total"] = city_all["variable_cm"] - city_all["store_costs"]
        city_all["cm_per_order"] = city_all["cm_total"] / city_all["orders"]
        city_all["refund_rate_pct"] = 100.0 * city_all["refund_amount"] / city_all["gross_gmv"]
        city_all["on_time_pct"] = 100.0 * city_all["on_time_orders"] / city_all["orders"]
        city_all = city_all.sort_values("net_gmv", ascending=False)

    city_dn = (
        filtered_orders.groupby(["city", "day_night"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            on_time_orders=("on_time_orders", "sum"),
            delivered_minutes_sum=("delivered_minutes_sum", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            variable_cm=("variable_cm", "sum"),
            store_costs_allocated=("store_costs_allocated", "sum"),
        )
    )
    if len(city_dn) > 0:
        if use_spine:
            sn_city = filtered_store_nights.groupby("city", as_index=False)["fixed_store_cost"].sum()
            city_dn = city_dn.merge(sn_city, on="city", how="left")
            city_dn["store_costs"] = np.where(
                city_dn["day_night"] == "Night", city_dn["fixed_store_cost"].fillna(0.0), 0.0
            )
        else:
            city_dn["store_costs"] = city_dn["store_costs_allocated"]
        city_dn["cm_total"] = city_dn["variable_cm"] - city_dn["store_costs"]
        city_dn["cm_per_order"] = city_dn["cm_total"] / city_dn["orders"]
        city_dn["on_time_pct"] = 100.0 * city_dn["on_time_orders"] / city_dn["orders"]
        city_dn["avg_delivery_min"] = city_dn["delivered_minutes_sum"] / city_dn["orders"]
        city_dn["refund_rate_pct"] = 100.0 * city_dn["refund_amount"] / city_dn["gross_gmv"]

    # 3. Hourly 0-23 distribution & CM
    hourly = (
        filtered_orders.groupby(["hour_ist", "day_night"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refund_amount=("refund_amount", "sum"),
            net_gmv=("net_gmv", "sum"),
            contribution_margin=("contribution_margin", "sum"),
            variable_cm=("variable_cm", "sum"),
            on_time_orders=("on_time_orders", "sum"),
        )
        .sort_values("hour_ist")
    )
    if len(hourly) > 0:
        hourly["cm_per_order"] = hourly["contribution_margin"] / hourly["orders"]
        hourly["var_cm_per_order"] = hourly["variable_cm"] / hourly["orders"]
        hourly["refund_rate_pct"] = 100.0 * hourly["refund_amount"] / hourly["gross_gmv"]

    # 4. Weekly demand & CM trend
    weekly = (
        filtered_orders.groupby(["week_number", "day_night"], as_index=False)
        .agg(
            orders=("orders", "sum"),
            net_gmv=("net_gmv", "sum"),
            variable_cm=("variable_cm", "sum"),
            store_costs_allocated=("store_costs_allocated", "sum"),
        )
        .sort_values(["week_number", "day_night"])
    )
    if len(weekly) > 0:
        if use_spine:
            sn_wk = filtered_store_nights.groupby("week_number", as_index=False)["fixed_store_cost"].sum()
            weekly = weekly.merge(sn_wk, on="week_number", how="left")
            weekly["store_costs"] = np.where(
                weekly["day_night"] == "Night", weekly["fixed_store_cost"].fillna(0.0), 0.0
            )
        else:
            weekly["store_costs"] = weekly["store_costs_allocated"]
        weekly["cm_total"] = weekly["variable_cm"] - weekly["store_costs"]
        weekly["cm_per_order"] = weekly["cm_total"] / weekly["orders"]

    # 5. Store-night profitability (across filtered night-enabled store-nights)
    if len(filtered_store_nights) > 0:
        if len(fs.experiment_groups) == 2:
            store_prof = (
                filtered_store_nights.groupby(["store_id", "city"], as_index=False)
                .agg(
                    store_nights=("order_date_ist", "count"),
                    night_orders=("night_orders", "sum"),
                    net_gmv=("net_gmv", "sum"),
                    variable_cm=("variable_cm", "sum"),
                    store_costs=("fixed_store_cost", "sum"),
                )
            )
        else:
            # Experiment-subset store view using filtered order cube
            night_sub = filtered_orders[filtered_orders["is_night"]]
            store_prof = (
                night_sub.groupby(["store_id", "city"], as_index=False)
                .agg(
                    night_orders=("orders", "sum"),
                    net_gmv=("net_gmv", "sum"),
                    variable_cm=("variable_cm", "sum"),
                    store_costs=("store_costs_allocated", "sum"),
                )
            )
            sn_cnt = filtered_store_nights.groupby("store_id", as_index=False)["order_date_ist"].count().rename(
                columns={"order_date_ist": "store_nights"}
            )
            store_prof = store_prof.merge(sn_cnt, on="store_id", how="left")
        store_prof["orders_per_store_night"] = store_prof["night_orders"] / store_prof["store_nights"]
        store_prof["cm_total"] = store_prof["variable_cm"] - store_prof["store_costs"]
        store_prof["cm_per_order"] = np.where(
            store_prof["night_orders"] > 0, store_prof["cm_total"] / store_prof["night_orders"], np.nan
        )
        store_prof["var_cm_per_order"] = np.where(
            store_prof["night_orders"] > 0, store_prof["variable_cm"] / store_prof["night_orders"], np.nan
        )
        store_prof = store_prof.sort_values("cm_per_order", ascending=True)
    else:
        store_prof = pd.DataFrame()

    # 6. Night repeat distribution
    nc_mask = (
        night_cust["city"].isin(fs.cities)
        & night_cust["store_id"].isin(fs.stores)
        & night_cust["week_number"].isin(fs.weeks)
        & night_cust["hour_band"].isin(fs.hour_bands)
        & night_cust["experiment_group"].isin(fs.experiment_groups)
    )
    nc_sub = night_cust.loc[nc_mask] if "Night" in fs.day_night else night_cust.iloc[0:0]
    if len(nc_sub) > 0:
        cust_ord = nc_sub.groupby(["cust_num", "city", "experiment_group"], as_index=False)["night_orders"].sum()
        cust_tot = nc_sub.groupby("cust_num", as_index=False)["night_orders"].sum()
        cust_tot["bucket"] = np.where(
            cust_tot["night_orders"] >= 5, "5+ Orders", cust_tot["night_orders"].astype(str) + " Order(s)"
        )
        cust_tot["bucket"] = cust_tot["bucket"].replace({"1 Order(s)": "1 Order", "2 Order(s)": "2 Orders", "3 Order(s)": "3 Orders", "4 Order(s)": "4 Orders"})
        repeat_dist = cust_tot.groupby("bucket", as_index=False)["cust_num"].count().rename(columns={"cust_num": "customers"})
        repeat_city = (
            nc_sub.groupby(["cust_num", "city"], as_index=False)["night_orders"]
            .sum()
            .assign(is_repeat=lambda d: d["night_orders"] >= 2)
            .groupby("city", as_index=False)
            .agg(customers=("cust_num", "count"), repeat_customers=("is_repeat", "sum"))
        )
        repeat_city["repeat_rate_pct"] = 100.0 * repeat_city["repeat_customers"] / repeat_city["customers"]
    else:
        repeat_dist = pd.DataFrame()
        repeat_city = pd.DataFrame()

    # 7. Dynamic Experiment comparison filtered by City & Post-launch Weeks
    post_weeks = [w for w in fs.weeks if w >= 9]
    exp_u = exp_city_users[exp_city_users["city"].isin(fs.cities)].groupby("experiment_group", as_index=False)["assigned_users"].sum()
    exp_w = exp_city_weekly[
        exp_city_weekly["city"].isin(fs.cities) & exp_city_weekly["week_number"].isin(post_weeks)
    ]
    if len(exp_u) == 2 and len(exp_w) > 0:
        exp_grp = (
            exp_w.groupby("experiment_group", as_index=False)
            .agg(
                night_orders=("night_orders", "sum"),
                day_orders=("day_orders", "sum"),
                night_gmv=("night_gmv", "sum"),
                night_var_cm=("night_var_cm", "sum"),
                night_full_cm=("night_full_cm", "sum"),
            )
            .merge(exp_u, on="experiment_group", how="left")
        )
        exp_grp["night_orders_per_user"] = exp_grp["night_orders"] / exp_grp["assigned_users"]
        exp_grp["night_gmv_per_user"] = exp_grp["night_gmv"] / exp_grp["assigned_users"]
        exp_grp["night_var_cm_per_user"] = exp_grp["night_var_cm"] / exp_grp["assigned_users"]
        exp_grp["night_var_cm_per_order"] = exp_grp["night_var_cm"] / exp_grp["night_orders"]
        exp_grp["night_full_cm_per_order"] = exp_grp["night_full_cm"] / exp_grp["night_orders"]

        exp_wk = (
            exp_w.groupby(["week_number", "experiment_group"], as_index=False)
            .agg(night_orders=("night_orders", "sum"), night_var_cm=("night_var_cm", "sum"))
            .merge(exp_u, on="experiment_group", how="left")
        )
        exp_wk["night_orders_per_user"] = exp_wk["night_orders"] / exp_wk["assigned_users"]
    else:
        exp_grp = pd.DataFrame()
        exp_wk = pd.DataFrame()

    return {
        "night_vs_day": nd,
        "city_all": city_all,
        "city_dn": city_dn,
        "hourly": hourly,
        "weekly": weekly,
        "store_prof": store_prof,
        "repeat_dist": repeat_dist,
        "repeat_city": repeat_city,
        "exp_grp": exp_grp,
        "exp_wk": exp_wk,
    }
