"""Automated verification tests for M2 Unit Economics & M3 12 Business Questions."""

from __future__ import annotations

import json

import duckdb
import pandas as pd

from src.config import DUCKDB_PATH, PROCESSED_DIR, RAW_DIR


def test_cost_sheet_parameters_and_store_night_allocation() -> None:
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cs = json.load(f)
    sn = pd.read_parquet(PROCESSED_DIR / "store_nights_calendar.parquet")

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    nd = con.execute("SELECT * FROM v_ue_night_vs_day").df()
    city_n = con.execute("SELECT * FROM v_ue_city_night").df()
    store_n = con.execute("SELECT * FROM v_ue_store_night").df()
    hourly = con.execute("SELECT * FROM v_ue_hourly").df()
    weekly = con.execute("SELECT * FROM v_ue_weekly").df()
    con.close()

    expected_fixed_total = len(sn) * float(cs["night_store_cost_per_store_per_night_inr"])
    assert len(sn) == 896
    assert expected_fixed_total == 896 * 2300.0

    night_row = nd.loc[nd["day_night"] == "Night"].iloc[0]
    day_row = nd.loc[nd["day_night"] == "Day"].iloc[0]

    # Exact fixed store cost allocation across totals, cities, stores, hours, and weeks
    assert abs(night_row["store_costs"] - expected_fixed_total) < 1e-6
    assert abs(day_row["store_costs"] - 0.0) < 1e-6
    assert abs(city_n["store_costs"].sum() - expected_fixed_total) < 1e-6
    assert abs(store_n["store_costs"].sum() - expected_fixed_total) < 1e-6
    assert abs(weekly.loc[weekly["day_night"] == "Night", "store_costs"].sum() - expected_fixed_total) < 1e-6

    # Contribution margin sum reconciliation across every aggregation dimension
    total_post_cm = float(nd["cm_total"].sum())
    assert abs((city_n["cm_total"].sum() + day_row["cm_total"]) - total_post_cm) < 1e-4
    assert abs((store_n["cm_total"].sum() + day_row["cm_total"]) - total_post_cm) < 1e-4
    assert abs(hourly["cm_total"].sum() - total_post_cm) < 1e-4
    post_weekly_cm = weekly.loc[weekly["week_number"] >= 9, "cm_total"].sum()
    assert abs(post_weekly_cm - total_post_cm) < 1e-4


def test_no_double_subtraction_of_discounts_or_refunds() -> None:
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    sample = con.execute(
        """
        SELECT gmv, refund_amount, net_gmv, discount, delivery_fee,
               rider_cost_per_order, packaging_cost, night_store_cost_allocated,
               net_revenue, contribution_margin
        FROM order_unit_economics
        WHERE since_launch AND refund_amount > 0 AND discount > 0
        LIMIT 200
        """
    ).df()
    con.close()

    assert len(sample) > 0
    expected_net_rev = 0.22 * (sample["net_gmv"] - sample["discount"]) + sample["delivery_fee"]
    expected_cm = (
        expected_net_rev
        - sample["rider_cost_per_order"]
        - sample["packaging_cost"]
        - sample["night_store_cost_allocated"]
    )
    assert (sample["net_revenue"] - expected_net_rev).abs().max() < 1e-8
    assert (sample["contribution_margin"] - expected_cm).abs().max() < 1e-8


def test_all_12_business_questions_sql_match_pandas() -> None:
    with open(PROCESSED_DIR / "m2_m3_results.json", "r", encoding="utf-8") as f:
        res = json.load(f)
    q = res["twelve_questions"]
    assert set(q.keys()) == {f"Q{i:02d}" for i in range(1, 13)}

    df = pd.read_parquet(PROCESSED_DIR / "order_unit_economics.parquet")
    exp = pd.read_parquet(PROCESSED_DIR / "customers_experiment.parquet")
    post = df[df["since_launch"]].copy()
    night = post[post["is_night"]]
    day = post[~post["is_night"]]

    # Q1: Delivered orders across 16 weeks
    assert q["Q01"][0]["delivered_orders_clean"] == len(df) == 316981

    # Q2: Net GMV by city since launch ranked
    q2_df = pd.DataFrame(q["Q02"])
    pd_q2 = post.groupby("city")["net_gmv"].sum().sort_values(ascending=False)
    assert list(q2_df["city"]) == list(pd_q2.index)
    for _, r in q2_df.iterrows():
        assert abs(r["net_gmv"] - round(float(pd_q2[r["city"]]), 2)) < 0.02

    # Q3: Night share %
    assert abs(q["Q03"][0]["night_order_share_pct"] - round(100.0 * len(night) / len(post), 4)) < 1e-4

    # Q4: AOV (GMV) Night & Day
    q4_map = {r["day_night"]: r["avg_gmv_inr"] for r in q["Q04"]}
    assert abs(q4_map["Night"] - round(float(night["gmv"].mean()), 2)) < 0.02
    assert abs(q4_map["Day"] - round(float(day["gmv"].mean()), 2)) < 0.02

    # Q5: On-time % Night & Day
    q5_map = {r["day_night"]: r["on_time_pct"] for r in q["Q05"]}
    assert abs(q5_map["Night"] - round(100.0 * float(night["is_on_time"].mean()), 4)) < 1e-4
    assert abs(q5_map["Day"] - round(float(100.0 * day["is_on_time"].mean()), 4)) < 1e-4

    # Q6: CM per order Night & Day
    q6_map = {r["day_night"]: r["cm_per_order_inr"] for r in q["Q06"]}
    assert abs(q6_map["Night"] - round(float(night["contribution_margin"].mean()), 2)) < 0.02
    assert abs(q6_map["Day"] - round(float(day["contribution_margin"].mean()), 2)) < 0.02

    # Q7: City with most negative CM per night order
    assert q["Q07"][0]["city"] == "Hyderabad"
    assert q["Q07"][0]["cm_per_night_order_inr"] < q["Q07"][1]["cm_per_night_order_inr"]

    # Q8: Night repeat rate
    night_counts = night.groupby("customer_id").size()
    pd_repeat = round(100.0 * float((night_counts >= 2).sum()) / len(night_counts), 4)
    assert abs(q["Q08"][0]["night_repeat_rate_pct"] - pd_repeat) < 1e-4

    # Q9: Refund rate Night & Day
    q9_map = {r["day_night"]: r["refund_rate_pct"] for r in q["Q09"]}
    assert abs(q9_map["Night"] - round(100.0 * float(night["refund_amount"].sum() / night["gmv"].sum()), 4)) < 1e-4
    assert abs(q9_map["Day"] - round(100.0 * float(day["refund_amount"].sum() / day["gmv"].sum()), 4)) < 1e-4

    # Q10 & Q11: Raw duplicate removal and UTC rows
    assert q["Q10"][0]["duplicate_rows_removed"] == 3702
    assert q["Q11"][0]["raw_utc_rows"] == 102224

    # Q12: Experiment night orders per assigned user & % lift
    user_n = (
        exp[["customer_id", "experiment_group"]]
        .merge(night.groupby("customer_id").size().rename("n"), on="customer_id", how="left")
        .fillna({"n": 0})
    )
    grp_means = user_n.groupby("experiment_group")["n"].mean()
    pd_lift = 100.0 * (grp_means["free_delivery"] - grp_means["control"]) / grp_means["control"]
    q12 = q["Q12"][0]
    assert abs(q12["free_delivery_orders_per_user"] - round(float(grp_means["free_delivery"]), 6)) < 1e-6
    assert abs(q12["control_orders_per_user"] - round(float(grp_means["control"]), 6)) < 1e-6
    assert abs(q12["pct_lift"] - round(float(pd_lift), 4)) < 1e-4
