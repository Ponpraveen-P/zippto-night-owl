"""Unit economics (M2) and 12 business questions (M3) computation and export module.

Executes sql/02_contribution_margin.sql and sql/03_twelve_business_questions.sql inside
DuckDB, cross-checks against cost_sheet.json and Pandas, and writes processed
summary artifacts for notebooks, reports, and tests.
"""

from __future__ import annotations

import json
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.config import DUCKDB_PATH, PROCESSED_DIR, RAW_DIR, SQL_DIR


def run_unit_economics_and_questions() -> dict[str, Any]:
    """Execute M2 and M3 SQL layers, validate cost_sheet parity, and save JSON/Parquet outputs."""
    with open(RAW_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    # Assert SQL constants align with cost_sheet.json
    assert float(cost_sheet["gross_margin_on_goods"]) == 0.22
    assert float(cost_sheet["packaging_cost_per_order"]) == 7.0
    assert float(cost_sheet["night_store_cost_per_store_per_night_inr"]) == 2300.0

    con = duckdb.connect(str(DUCKDB_PATH))
    sql_cm = (SQL_DIR / "02_contribution_margin.sql").read_text(encoding="utf-8")
    con.execute(sql_cm)

    sql_q12 = (SQL_DIR / "03_twelve_business_questions.sql").read_text(encoding="utf-8")
    con.execute(sql_q12)

    # Fetch M2 unit economics views
    ue_night_day = con.execute("SELECT * FROM v_ue_night_vs_day").df()
    ue_city_night = con.execute("SELECT * FROM v_ue_city_night").df()
    ue_store_night = con.execute("SELECT * FROM v_ue_store_night").df()
    ue_hourly = con.execute("SELECT * FROM v_ue_hourly").df()
    ue_weekly = con.execute("SELECT * FROM v_ue_weekly").df()

    # Additional breakouts: City x Day/Night, Experiment x Night, Promo x Day/Night
    ue_city_day_night = con.execute(
        """
        WITH fixed_city AS (
            SELECT city, 'Night' AS day_night, SUM(store_night_fixed_cost) AS store_costs
            FROM store_nights_calendar GROUP BY city
        ),
        ord AS (
            SELECT
                city, day_night,
                COUNT(*) AS orders,
                SUM(gmv) AS gross_gmv,
                SUM(refund_amount) AS refunds,
                SUM(net_gmv) AS net_gmv,
                SUM(discount) AS discounts,
                SUM(delivery_fee) AS delivery_fees,
                SUM(net_revenue) AS net_revenue,
                SUM(rider_cost_per_order) AS rider_costs,
                SUM(packaging_cost) AS packaging_costs,
                SUM(variable_cm) AS variable_cm_total
            FROM order_unit_economics
            WHERE since_launch
            GROUP BY city, day_night
        )
        SELECT
            o.city, o.day_night, o.orders,
            o.gross_gmv, o.refunds, o.net_gmv, o.discounts, o.delivery_fees,
            o.net_revenue, o.rider_costs, o.packaging_costs,
            COALESCE(f.store_costs, 0.0) AS store_costs,
            (o.variable_cm_total / o.orders) AS variable_cm_per_order,
            ((o.variable_cm_total - COALESCE(f.store_costs, 0.0)) / o.orders) AS cm_per_order,
            (o.variable_cm_total - COALESCE(f.store_costs, 0.0)) AS cm_total
        FROM ord o
        LEFT JOIN fixed_city f ON o.city = f.city AND o.day_night = f.day_night
        ORDER BY o.day_night DESC, cm_per_order ASC
        """
    ).df()

    ue_night_by_exp = con.execute(
        """
        SELECT
            city,
            experiment_group,
            COUNT(*) AS night_orders,
            ROUND(AVG(gmv), 2) AS aov_gmv,
            ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
            ROUND(AVG(variable_cm), 2) AS variable_cm_per_order,
            ROUND(AVG(contribution_margin), 2) AS cm_per_order,
            ROUND(SUM(contribution_margin), 2) AS cm_total
        FROM order_unit_economics
        WHERE since_launch AND is_night
        GROUP BY city, experiment_group
        ORDER BY city, experiment_group
        """
    ).df()

    # Fetch all 12 business questions from SQL views
    q_results = {}
    for i in range(1, 13):
        df_q = con.execute(f"SELECT * FROM v_q{i:02d}").df()
        q_results[f"Q{i:02d}"] = df_q.to_dict(orient="records")

    # Save enriched order_unit_economics parquet locally for Day 4+ notebooks & dashboard
    order_ue_df = con.execute("SELECT * FROM order_unit_economics").df()
    order_ue_df.to_parquet(PROCESSED_DIR / "order_unit_economics.parquet", index=False, compression="zstd")
    con.close()

    # Independent Pandas check for Q6 & Q12 reconciliation
    post = order_ue_df[order_ue_df["since_launch"]].copy()
    night_orders = post[post["is_night"]]
    day_orders = post[~post["is_night"]]
    sn_cal = pd.read_parquet(PROCESSED_DIR / "store_nights_calendar.parquet")
    expected_fixed_night = len(sn_cal) * 2300.0
    assert abs(float(ue_night_day.loc[ue_night_day["day_night"] == "Night", "store_costs"].iloc[0]) - expected_fixed_night) < 1e-6
    assert abs(float(night_orders["contribution_margin"].sum()) - float(ue_night_day.loc[ue_night_day["day_night"] == "Night", "cm_total"].iloc[0])) < 1e-4
    assert abs(float(day_orders["contribution_margin"].sum()) - float(ue_night_day.loc[ue_night_day["day_night"] == "Day", "cm_total"].iloc[0])) < 1e-4

    summary = {
        "night_vs_day": ue_night_day.to_dict(orient="records"),
        "city_night": ue_city_night.to_dict(orient="records"),
        "city_day_night": ue_city_day_night.to_dict(orient="records"),
        "store_night": ue_store_night.to_dict(orient="records"),
        "hourly": ue_hourly.to_dict(orient="records"),
        "weekly": ue_weekly.to_dict(orient="records"),
        "night_by_experiment_city": ue_night_by_exp.to_dict(orient="records"),
        "twelve_questions": q_results,
    }
    with open(PROCESSED_DIR / "m2_m3_results.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=str)

    return summary


if __name__ == "__main__":
    res = run_unit_economics_and_questions()
    print("=== 12 QUESTIONS SUMMARY ===")
    for k, v in res["twelve_questions"].items():
        print(k, "->", v)
    print("\n=== NIGHT VS DAY UNIT ECONOMICS ===")
    print(pd.DataFrame(res["night_vs_day"]).to_string())
    print("\n=== CITY NIGHT UNIT ECONOMICS ===")
    print(pd.DataFrame(res["city_night"]).to_string())
    print("\n=== NIGHT BY EXPERIMENT & CITY ===")
    print(pd.DataFrame(res["night_by_experiment_city"]).to_string())
