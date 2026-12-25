"""Automated verification tests for M4 Experiment Analysis & M5 Dashboard Consistency."""

from __future__ import annotations

import json

from dashboard.components.charts import (
    chart_1_night_vs_day,
    chart_2_city_net_gmv,
    chart_3_city_cm,
    chart_4_hourly_orders,
    chart_5_hourly_cm,
    chart_6_weekly_demand,
    chart_7_ontime_performance,
    chart_8_repeat_customers,
    chart_9_refund_analysis,
    chart_10_experiment_comparison,
    chart_11_weekly_treatment_effect,
    chart_12_store_night_profitability,
)
from dashboard.components.metrics import (
    HOUR_BAND_ORDER,
    FilterState,
    apply_order_filters,
    apply_store_night_filters,
    build_filtered_aggregates,
    compute_kpis,
    load_dashboard_bundle,
)
from src.config import PROCESSED_DIR, PROJECT_ROOT


def test_experiment_randomization_and_novelty_decay() -> None:
    with open(PROCESSED_DIR / "m4_experiment_results.json", "r", encoding="utf-8") as f:
        m4 = json.load(f)
    with open(PROCESSED_DIR / "m2_m3_results.json", "r", encoding="utf-8") as f:
        m23 = json.load(f)

    ra = m4["randomization_audit"]
    assert ra["total_assigned_users"] == ra["unique_assigned_users"] == 42000
    assert ra["missing_assignments"] == 0
    assert ra["free_delivery_users"] + ra["control_users"] == 42000
    assert ra["srm_binom_p_value"] > 0.05
    assert ra["city_balance_p_value"] > 0.05

    # Q12 parity across SQL and M4 experiment module
    q12 = m23["twelve_questions"]["Q12"][0]
    itt_n = m4["itt_tests"]["night_orders_per_user"]
    assert abs(itt_n["free_delivery_mean"] - q12["free_delivery_orders_per_user"]) < 1e-5
    assert abs(itt_n["control_mean"] - q12["control_orders_per_user"]) < 1e-5
    assert abs(itt_n["rel_lift_pct"] - q12["pct_lift"]) < 1e-3

    # Variable CM destruction verified in both unadjusted ITT and covariate-adjusted OLS
    assert m4["itt_tests"]["night_var_cm_per_user"]["abs_diff"] < -10.0
    assert m4["itt_tests"]["night_var_cm_per_user"]["p_value_welch"] < 1e-10
    assert m4["covariate_adjusted_ols"]["night_var_cm_per_user"]["coef_treat"] < -10.0

    # Novelty decay from Week 9 to Week 16
    wk = m4["weekly_novelty"]
    assert wk[0]["week_number"] == 9 and wk[0]["pct_lift_orders_per_user"] > 30.0
    assert wk[-1]["week_number"] == 16 and abs(wk[-1]["pct_lift_orders_per_user"]) < 1.0
    assert m4["novelty_trend_regression"]["pct_lift_slope_per_week"] < 0.0
    assert m4["novelty_trend_regression"]["pct_lift_trend_p_value"] < 0.01


def test_dashboard_metrics_match_sql_and_reports() -> None:
    bundle = load_dashboard_bundle()
    oc = bundle["order_cube"]
    nc = bundle["night_cust"]
    sn = bundle["store_nights"]
    ecu = bundle["exp_city_users"]
    ecw = bundle["exp_city_weekly"]
    m23 = bundle["m2_m3"]
    q = m23["twelve_questions"]

    all_cities = tuple(sorted(oc["city"].unique()))
    all_stores = tuple(sorted(oc["store_id"].unique()))
    all_bands = tuple(b for b in HOUR_BAND_ORDER if b in oc["hour_band"].unique())
    all_exp = tuple(sorted(oc["experiment_group"].unique()))

    # Check 16-week total delivered orders (Q1)
    fs_16 = FilterState(
        cities=all_cities,
        stores=all_stores,
        weeks=tuple(range(1, 17)),
        day_night=("Night", "Day"),
        hour_bands=all_bands,
        experiment_groups=all_exp,
    )
    kpis_16 = compute_kpis(apply_order_filters(oc, fs_16), apply_store_night_filters(sn, fs_16), nc, fs_16)
    assert kpis_16["total_orders"] == q["Q01"][0]["delivered_orders_clean"] == 316981

    # Check Post-Launch default window (Q2-Q9)
    fs_post = FilterState(
        cities=all_cities,
        stores=all_stores,
        weeks=tuple(range(9, 17)),
        day_night=("Night", "Day"),
        hour_bands=all_bands,
        experiment_groups=all_exp,
    )
    f_ord = apply_order_filters(oc, fs_post)
    f_sn = apply_store_night_filters(sn, fs_post)
    kpis_post = compute_kpis(f_ord, f_sn, nc, fs_post)
    aggs = build_filtered_aggregates(f_ord, f_sn, nc, ecu, ecw, fs_post)

    assert kpis_post["total_orders"] == q["Q03"][0]["total_post_launch_orders"] == 173726
    assert kpis_post["night_orders"] == q["Q03"][0]["night_orders"] == 29343
    assert abs(kpis_post["night_share_pct"] - q["Q03"][0]["night_order_share_pct"]) < 1e-4
    assert abs(kpis_post["night_repeat_rate_pct"] - q["Q08"][0]["night_repeat_rate_pct"]) < 1e-4

    q6 = {r["day_night"]: r for r in q["Q06"]}
    assert abs(kpis_post["night_cm_per_order"] - q6["Night"]["cm_per_order_inr"]) < 0.01
    assert abs(kpis_post["day_cm_per_order"] - q6["Day"]["cm_per_order_inr"]) < 0.01

    # Check all 12 Plotly charts render non-empty traces in both Light & Dark themes
    for dark in (False, True):
        figs = [
            chart_1_night_vs_day(aggs["night_vs_day"], dark),
            chart_2_city_net_gmv(aggs["city_all"], dark),
            chart_3_city_cm(aggs["city_dn"], dark),
            chart_4_hourly_orders(aggs["hourly"], dark),
            chart_5_hourly_cm(aggs["hourly"], dark),
            chart_6_weekly_demand(aggs["weekly"], dark),
            chart_7_ontime_performance(aggs["city_dn"], dark),
            chart_8_repeat_customers(aggs["repeat_dist"], aggs["repeat_city"], dark),
            chart_9_refund_analysis(aggs["city_dn"], dark),
            chart_10_experiment_comparison(aggs["exp_grp"], dark),
            chart_11_weekly_treatment_effect(aggs["exp_wk"], bundle["m4_exp"], True, dark),
            chart_12_store_night_profitability(aggs["store_prof"], dark),
        ]
        for fig in figs:
            assert len(fig.data) > 0


def test_dashboard_all_filters_slice_cleanly() -> None:
    bundle = load_dashboard_bundle()
    oc = bundle["order_cube"]
    nc = bundle["night_cust"]
    sn = bundle["store_nights"]
    ecu = bundle["exp_city_users"]
    ecw = bundle["exp_city_weekly"]

    # Slice: City=Hyderabad, Stores=SHYD00..SHYD03, Weeks 9-12, Night only, free_delivery only
    fs_sub = FilterState(
        cities=("Hyderabad",),
        stores=("SHYD00", "SHYD01", "SHYD02", "SHYD03"),
        weeks=(9, 10, 11, 12),
        day_night=("Night",),
        hour_bands=("Night (00-04)",),
        experiment_groups=("free_delivery",),
    )
    f_ord = apply_order_filters(oc, fs_sub)
    f_sn = apply_store_night_filters(sn, fs_sub)
    kpis = compute_kpis(f_ord, f_sn, nc, fs_sub)
    aggs = build_filtered_aggregates(f_ord, f_sn, nc, ecu, ecw, fs_sub)

    assert kpis["total_orders"] == kpis["night_orders"] > 0
    assert kpis["night_share_pct"] == 100.0
    assert kpis["night_cm_per_order"] < 0
    assert len(aggs["store_prof"]) == 4
    assert len(chart_12_store_night_profitability(aggs["store_prof"], False).data) > 0


def test_streamlit_app_renders_without_errors() -> None:
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(PROJECT_ROOT / "dashboard" / "app.py", default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.tabs) == 5
    # Verify Dark Theme toggle, 16-week toggle, and Ask-the-Data input
    at.sidebar.toggle[0].set_value(True).run()
    assert not at.exception
    at.sidebar.radio[0].set_value("All 16 Weeks (Weeks 1–16)").run()
    assert not at.exception
    if len(at.text_input) > 0:
        at.text_input[0].set_value("Which city loses the most money at night?").run()
        assert not at.exception
