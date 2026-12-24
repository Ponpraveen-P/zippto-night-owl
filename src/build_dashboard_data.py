"""Build lightweight, SQL-verified aggregate cubes for the Streamlit dashboard (M5).

Generates compact (<250 KB total) anonymous Parquet/JSON files under data/dashboard/
so the interactive dashboard loads fast locally and deploys cleanly to Streamlit
Community Cloud without exposing raw order or customer-level CSV data.
"""

from __future__ import annotations

import json
import shutil
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.config import DUCKDB_PATH, PROCESSED_DIR, PROJECT_ROOT

DASHBOARD_DATA_DIR = PROJECT_ROOT / "data" / "dashboard"


def build_dashboard_datasets() -> dict[str, Any]:
    """Generate and reconcile compact dashboard datasets against DuckDB."""
    DASHBOARD_DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)

    # 1. Aggregated Order Cube across all 6 dashboard filter dimensions
    order_cube = con.execute(
        """
        SELECT
            city,
            store_id,
            night_enabled,
            week_number::SMALLINT AS week_number,
            since_launch,
            hour_ist::SMALLINT AS hour_ist,
            hour_band,
            is_night,
            day_night,
            experiment_group,
            COUNT(*)::INTEGER AS orders,
            SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END)::INTEGER AS on_time_orders,
            SUM(delivered_minutes)::BIGINT AS delivered_minutes_sum,
            SUM(CASE WHEN is_refunded THEN 1 ELSE 0 END)::INTEGER AS refunded_orders,
            SUM(gmv) AS gross_gmv,
            SUM(refund_amount) AS refund_amount,
            SUM(net_gmv) AS net_gmv,
            SUM(discount) AS discounts,
            SUM(delivery_fee) AS delivery_fees,
            SUM(net_revenue) AS net_revenue,
            SUM(net_revenue_gross_basis) AS net_revenue_gross_basis,
            SUM(rider_cost_per_order) AS rider_costs,
            SUM(packaging_cost) AS packaging_costs,
            SUM(night_store_cost_allocated) AS store_costs_allocated,
            SUM(variable_cm) AS variable_cm,
            SUM(contribution_margin) AS contribution_margin,
            SUM(contribution_margin_gross_basis) AS contribution_margin_gross_basis,
            SUM(contribution_margin_full_refund_basis) AS contribution_margin_full_refund_basis
        FROM order_unit_economics
        GROUP BY
            city, store_id, night_enabled, week_number, since_launch,
            hour_ist, hour_band, is_night, day_night, experiment_group
        """
    ).df()

    # 2. Anonymous Night Customer Frequency Cube (supports dynamic filtered Repeat Rate)
    night_cust_cube = con.execute(
        """
        WITH cust_idx AS (
            SELECT
                customer_id,
                DENSE_RANK() OVER (ORDER BY customer_id)::INTEGER AS cust_num
            FROM order_unit_economics
            WHERE since_launch AND is_night
            GROUP BY customer_id
        )
        SELECT
            c.cust_num,
            o.city,
            o.store_id,
            o.week_number::SMALLINT AS week_number,
            o.hour_ist::SMALLINT AS hour_ist,
            o.hour_band,
            o.experiment_group,
            COUNT(*)::SMALLINT AS night_orders
        FROM order_unit_economics o
        JOIN cust_idx c ON o.customer_id = c.customer_id
        WHERE o.since_launch AND o.is_night
        GROUP BY
            c.cust_num, o.city, o.store_id, o.week_number,
            o.hour_ist, o.hour_band, o.experiment_group
        """
    ).df()

    # 3. Store-night calendar enriched with store-night variable economics
    store_nights = con.execute(
        """
        WITH sn_ord AS (
            SELECT
                store_id,
                order_date_ist,
                COUNT(*)::INTEGER AS night_orders_chk,
                SUM(net_gmv) AS net_gmv,
                SUM(variable_cm) AS variable_cm
            FROM order_unit_economics
            WHERE since_launch AND is_night
            GROUP BY store_id, order_date_ist
        )
        SELECT
            sn.store_id,
            sn.city,
            CAST(sn.order_date_ist AS VARCHAR) AS order_date_ist,
            sn.week_number::SMALLINT AS week_number,
            sn.night_orders::INTEGER AS night_orders,
            sn.store_night_fixed_cost AS fixed_store_cost,
            COALESCE(o.net_gmv, 0.0) AS net_gmv,
            COALESCE(o.variable_cm, 0.0) AS variable_cm,
            (COALESCE(o.variable_cm, 0.0) - sn.store_night_fixed_cost) AS store_night_cm
        FROM store_nights_calendar sn
        LEFT JOIN sn_ord o
            ON sn.store_id = o.store_id AND sn.order_date_ist = o.order_date_ist
        ORDER BY sn.order_date_ist, sn.store_id
        """
    ).df()

    # 4. Assigned users per (city, experiment_group) and weekly night orders per (city, week, experiment_group)
    exp_users = pd.read_parquet(PROCESSED_DIR / "customers_experiment.parquet")
    exp_city_users = (
        exp_users.groupby(["city", "experiment_group"], as_index=False)
        .agg(assigned_users=("customer_id", "count"))
    )

    exp_city_weekly = con.execute(
        """
        SELECT
            city,
            week_number::SMALLINT AS week_number,
            experiment_group,
            COUNT(*) FILTER (WHERE is_night)::INTEGER AS night_orders,
            COUNT(*) FILTER (WHERE NOT is_night)::INTEGER AS day_orders,
            COUNT(*)::INTEGER AS total_orders,
            SUM(gmv) FILTER (WHERE is_night) AS night_gmv,
            SUM(variable_cm) FILTER (WHERE is_night) AS night_var_cm,
            SUM(contribution_margin) FILTER (WHERE is_night) AS night_full_cm,
            SUM(variable_cm) AS total_var_cm
        FROM order_unit_economics
        WHERE since_launch
        GROUP BY city, week_number, experiment_group
        ORDER BY week_number, city, experiment_group
        """
    ).df()

    con.close()

    # Export compact zstd Parquet files
    order_cube.to_parquet(DASHBOARD_DATA_DIR / "order_cube.parquet", index=False, compression="zstd")
    night_cust_cube.to_parquet(DASHBOARD_DATA_DIR / "night_customer_cube.parquet", index=False, compression="zstd")
    store_nights.to_parquet(DASHBOARD_DATA_DIR / "store_nights.parquet", index=False, compression="zstd")
    exp_city_users.to_parquet(DASHBOARD_DATA_DIR / "exp_city_users.parquet", index=False, compression="zstd")
    exp_city_weekly.to_parquet(DASHBOARD_DATA_DIR / "exp_city_weekly.parquet", index=False, compression="zstd")

    # Copy verified lightweight JSON audit & experiment summaries
    for fname in ["cleaning_audit.json", "m2_m3_results.json", "m4_experiment_results.json"]:
        shutil.copy2(PROCESSED_DIR / fname, DASHBOARD_DATA_DIR / fname)

    # Reconcile totals against m2_m3_results.json
    with open(PROCESSED_DIR / "m2_m3_results.json", "r", encoding="utf-8") as f:
        m23 = json.load(f)
    q1 = m23["twelve_questions"]["Q01"][0]["delivered_orders_clean"]
    assert int(order_cube["orders"].sum()) == q1
    post_cube = order_cube[order_cube["since_launch"]]
    assert int(post_cube.loc[post_cube["is_night"], "orders"].sum()) == 29343
    assert int(night_cust_cube["cust_num"].nunique()) == 8968
    assert int(night_cust_cube["night_orders"].sum()) == 29343
    assert abs(float(store_nights["fixed_store_cost"].sum()) - 896 * 2300.0) < 1e-6

    sizes = {p.name: p.stat().st_size for p in sorted(DASHBOARD_DATA_DIR.iterdir())}
    return {"total_bytes": sum(sizes.values()), "files": sizes}


if __name__ == "__main__":
    info = build_dashboard_datasets()
    print(json.dumps(info, indent=2))
