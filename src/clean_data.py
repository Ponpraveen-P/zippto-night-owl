"""Reproducible data-cleaning pipeline for Zippto Night Owl (Day 2 / M1).

Reads untouched raw files from data/raw/, applies documented cleaning steps
without overwriting raw inputs, writes cleaned datasets to data/cleaned/ and
data/processed/, builds DuckDB tables, and cross-validates against sql/01_data_cleaning.sql.
"""

from __future__ import annotations

import json
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from src.config import (
    CITY_MAP,
    CLEANED_DIR,
    DUCKDB_PATH,
    IST_TZ,
    LAUNCH_START_IST,
    NIGHT_HOURS,
    PROCESSED_DIR,
    RAW_DIR,
    SQL_DIR,
    WEEK1_START_IST,
)


def normalize_city(series: pd.Series) -> pd.Series:
    """Trim whitespace, lowercase, and map city aliases to 4 canonical names."""
    cleaned = series.astype("string").str.strip().str.lower().map(CITY_MAP)
    if cleaned.isna().any():
        bad = series[cleaned.isna()].unique().tolist()
        raise ValueError(f"Unmapped city values discovered: {bad}")
    return cleaned


def convert_timestamps_to_ist(df: pd.DataFrame) -> pd.Series:
    """Convert mixed UTC (legacy_pos) and IST (app) created_at strings to naive IST timestamps."""
    is_utc = df["source_system"] == "legacy_pos"
    unexpected_src = set(df["source_system"].unique()) - {"app", "legacy_pos"}
    if unexpected_src:
        raise ValueError(f"Unexpected source_system values: {unexpected_src}")

    ist_series = pd.Series(pd.NaT, index=df.index, dtype="datetime64[us]")
    if is_utc.any():
        utc_parsed = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True)
        ist_converted = utc_parsed.dt.tz_convert(IST_TZ).dt.tz_localize(None)
        ist_series.loc[is_utc] = ist_converted.astype("datetime64[us]")
    if (~is_utc).any():
        app_parsed = pd.to_datetime(df.loc[~is_utc, "created_at"], format="%Y-%m-%d %H:%M:%S")
        ist_series.loc[~is_utc] = app_parsed.astype("datetime64[us]")

    if ist_series.isna().any():
        raise ValueError("Null timestamps found after IST conversion.")
    return ist_series


def classify_hour_band(hour: int) -> str:
    """Map IST hour (0-23) to operational bands used in analysis and dashboarding."""
    if 0 <= hour <= 3:
        return "Night (00-04)"
    if 4 <= hour <= 5:
        return "Early Morning (04-06)"
    if 6 <= hour <= 11:
        return "Morning (06-12)"
    if 12 <= hour <= 16:
        return "Afternoon (12-17)"
    if 17 <= hour <= 21:
        return "Evening Peak (17-22)"
    return "Late Evening (22-24)"


def run_cleaning_pipeline() -> dict[str, Any]:
    """Execute end-to-end cleaning, persist artifacts, and return audit summary."""
    CLEANED_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    raw_orders = pd.read_csv(RAW_DIR / "orders.csv", low_memory=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv", low_memory=False)
    stores = pd.read_csv(RAW_DIR / "stores.csv", low_memory=False)
    riders = pd.read_csv(RAW_DIR / "riders.csv", low_memory=False)
    experiment = pd.read_csv(RAW_DIR / "experiment_assignment.csv", low_memory=False)
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv", low_memory=False)

    n_raw = len(raw_orders)

    # Audit raw timestamp and city anomalies prior to row removal
    n_raw_utc = int((raw_orders["source_system"] == "legacy_pos").sum())
    n_raw_app = int((raw_orders["source_system"] == "app").sum())
    n_raw_ends_z = int(raw_orders["created_at"].astype(str).str.endswith("Z").sum())
    if n_raw_utc != n_raw_ends_z:
        raise ValueError("UTC source_system mismatch with Z suffix")

    raw_orders["city_clean"] = normalize_city(raw_orders["city"])
    raw_orders["created_at_ist"] = convert_timestamps_to_ist(raw_orders)

    n_city_fixed_raw = int((raw_orders["city"] != raw_orders["city_clean"]).sum())
    n_city_whitespace_raw = int(
        (raw_orders["city"].astype(str) != raw_orders["city"].astype(str).str.strip()).sum()
    )

    # Raw hour (naive slice) vs true IST hour for midnight misclassification measurement
    raw_naive_hour = pd.to_datetime(
        raw_orders["created_at"]
        .astype(str)
        .str.replace("T", " ", regex=False)
        .str.replace("Z", "", regex=False)
    ).dt.hour
    raw_orders["hour_ist"] = raw_orders["created_at_ist"].dt.hour
    n_midnight_flipped_raw = int(
        (raw_naive_hour.isin(NIGHT_HOURS) != raw_orders["hour_ist"].isin(NIGHT_HOURS)).sum()
    )

    # Step 1: Deterministic deduplication on (order_id, status), preferring 'app' over 'legacy_pos'
    raw_orders["_src_rank"] = np.where(raw_orders["source_system"] == "app", 0, 1)
    raw_orders_sorted = raw_orders.sort_values(
        by=["order_id", "status", "_src_rank", "city"], kind="mergesort"
    )
    is_dup = raw_orders_sorted.duplicated(subset=["order_id", "status"], keep="first")
    n_exact_dups_raw = int(
        raw_orders.drop(columns=["city_clean", "created_at_ist", "hour_ist", "_src_rank"])
        .duplicated(keep="first")
        .sum()
    )
    n_dups_removed = int(is_dup.sum())
    n_test_dups_inside = int(raw_orders_sorted.loc[is_dup, "is_test"].sum())
    n_nontest_dups = n_dups_removed - n_test_dups_inside

    dedup_orders = raw_orders_sorted.loc[~is_dup].drop(columns=["_src_rank"]).copy()
    n_after_dedup = len(dedup_orders)

    # Verify zero canonical disagreements across duplicate pairs
    check_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city_clean",
        "created_at_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ]
    if len(raw_orders[check_cols].drop_duplicates()) != n_after_dedup:
        raise ValueError("Duplicate rows differ on canonical fields after normalization!")

    # Step 2: Remove synthetic QA test orders
    n_raw_test_rows = int(raw_orders["is_test"].sum())
    n_test_removed = int(dedup_orders["is_test"].sum())
    real_orders = dedup_orders.loc[~dedup_orders["is_test"]].copy()
    n_after_test = len(real_orders)

    n_city_fixed_clean = int((real_orders["city"] != real_orders["city_clean"]).sum())
    n_utc_converted_clean = int((real_orders["source_system"] == "legacy_pos").sum())

    # Replace raw city with canonical city while retaining city_raw for auditability
    real_orders["city_raw"] = real_orders["city"]
    real_orders["city"] = real_orders["city_clean"]
    real_orders = real_orders.drop(columns=["city_clean"])

    # Step 3: Separate lifecycle statuses (CANCELLED, REFUNDED, DELIVERED)
    cancelled_orders = real_orders.loc[real_orders["status"] == "CANCELLED"].copy()
    refund_rows = real_orders.loc[real_orders["status"] == "REFUNDED"].copy()
    delivered_orders = real_orders.loc[real_orders["status"] == "DELIVERED"].copy()

    n_cancelled_removed = len(cancelled_orders)
    n_refund_rows_separated = len(refund_rows)
    n_delivered_clean = len(delivered_orders)

    # Validate foreign keys after test order removal
    if (~real_orders["customer_id"].isin(customers["customer_id"])).any():
        raise ValueError("Orphan customer_id values remain after removing test orders!")
    if (~real_orders["store_id"].isin(stores["store_id"])).any():
        raise ValueError("Orphan store_id values found!")
    if (~real_orders["rider_id"].isin(riders["rider_id"])).any():
        raise ValueError("Orphan rider_id values found!")

    # Cross-verify canonical order city against stores, riders, and customers
    merged_dim = (
        real_orders[["order_id", "city", "store_id", "rider_id", "customer_id"]]
        .merge(stores[["store_id", "city"]], on="store_id", suffixes=("", "_store"))
        .merge(riders[["rider_id", "city"]], on="rider_id", suffixes=("", "_rider"))
        .merge(customers[["customer_id", "city"]], on="customer_id", suffixes=("", "_cust"))
    )
    if not (
        (merged_dim["city"] == merged_dim["city_store"]).all()
        and (merged_dim["city"] == merged_dim["city_rider"]).all()
        and (merged_dim["city"] == merged_dim["city_cust"]).all()
    ):
        raise ValueError("Cross-table city mismatch found after normalization!")

    # Step 4: Link REFUNDED rows back to parent DELIVERED order via base_order_id
    refund_rows["base_order_id"] = refund_rows["order_id"].str.replace(r"-R$", "", regex=True)
    if not refund_rows["base_order_id"].isin(delivered_orders["order_id"]).all():
        raise ValueError("Found refund row not linked to a clean DELIVERED order!")
    if not refund_rows["base_order_id"].is_unique:
        raise ValueError("Multiple refund rows per order found!")

    refund_agg = refund_rows[["base_order_id", "gmv", "created_at_ist"]].rename(
        columns={
            "base_order_id": "order_id",
            "gmv": "refund_gmv_raw",
            "created_at_ist": "refund_created_at_ist",
        }
    )

    delivered_orders = delivered_orders.merge(refund_agg, on="order_id", how="left")
    delivered_orders["refund_gmv_raw"] = delivered_orders["refund_gmv_raw"].fillna(0.0)
    delivered_orders["refund_amount"] = -delivered_orders["refund_gmv_raw"]
    delivered_orders["is_refunded"] = delivered_orders["refund_amount"] > 0.0
    delivered_orders["net_gmv"] = delivered_orders["gmv"] - delivered_orders["refund_amount"]

    # Enrich DELIVERED orders with IST time features, SLA flag, store/experiment metadata
    launch_ts = pd.Timestamp(LAUNCH_START_IST)
    week1_ts = pd.Timestamp(WEEK1_START_IST)

    delivered_orders["order_date_ist"] = delivered_orders["created_at_ist"].dt.strftime("%Y-%m-%d")
    delivered_orders["hour_ist"] = delivered_orders["created_at_ist"].dt.hour.astype(int)
    delivered_orders["hour_band"] = delivered_orders["hour_ist"].map(classify_hour_band)
    delivered_orders["is_night"] = delivered_orders["hour_ist"].isin(NIGHT_HOURS)
    delivered_orders["day_night"] = np.where(delivered_orders["is_night"], "Night", "Day")
    delivered_orders["since_launch"] = delivered_orders["created_at_ist"] >= launch_ts
    delivered_orders["week_number"] = (
        ((delivered_orders["created_at_ist"] - week1_ts).dt.total_seconds() // (7 * 86400)).astype(int) + 1
    )
    delivered_orders["delivered_minutes"] = delivered_orders["delivered_minutes"].astype(int)
    delivered_orders["is_on_time"] = delivered_orders["delivered_minutes"] <= delivered_orders["promised_minutes"]

    delivered_orders = delivered_orders.merge(
        stores[["store_id", "night_enabled"]], on="store_id", how="left"
    )
    delivered_orders = delivered_orders.merge(
        experiment[["customer_id", "experiment_group"]], on="customer_id", how="left"
    )
    delivered_orders = delivered_orders.merge(
        rider_cost.rename(columns={"hour": "hour_ist"}), on="hour_ist", how="left"
    )

    raw_naive_hour_deliv = pd.to_datetime(
        delivered_orders["created_at"]
        .astype(str)
        .str.replace("T", " ", regex=False)
        .str.replace("Z", "", regex=False)
    ).dt.hour
    n_midnight_flipped_deliv = int(
        (raw_naive_hour_deliv.isin(NIGHT_HOURS) != delivered_orders["is_night"]).sum()
    )

    # Check refund shift impact on night/day and launch window
    ref_merged_parent = refund_rows.merge(
        delivered_orders[["order_id", "created_at_ist", "is_night", "since_launch"]],
        left_on="base_order_id",
        right_on="order_id",
        suffixes=("_ref", "_orig"),
    )
    ref_is_night_own = ref_merged_parent["created_at_ist_ref"].dt.hour.isin(NIGHT_HOURS)
    ref_post_own = ref_merged_parent["created_at_ist_ref"] >= launch_ts
    n_refund_night_flips = int((ref_is_night_own != ref_merged_parent["is_night"]).sum())
    n_refund_launch_flips = int((ref_post_own != ref_merged_parent["since_launch"]).sum())

    # Step 5: Build full Store-Night calendar spine (16 night-enabled stores x 56 nights = 896)
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()
    night_dates = pd.date_range("2026-09-28", "2026-11-22", freq="D").strftime("%Y-%m-%d")
    store_nights = (
        night_stores.assign(_k=1)
        .merge(pd.DataFrame({"order_date_ist": night_dates, "_k": 1}), on="_k")
        .drop(columns=["_k"])
    )
    store_nights["week_number"] = (
        ((pd.to_datetime(store_nights["order_date_ist"]) - pd.Timestamp("2026-09-28")).dt.days // 7) + 9
    )
    night_counts = (
        delivered_orders.loc[delivered_orders["since_launch"] & delivered_orders["is_night"]]
        .groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    store_nights = store_nights.merge(night_counts, on=["store_id", "order_date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)

    # Export cleaned CSVs and compact Parquet
    real_orders.to_csv(CLEANED_DIR / "orders_cleaned_all.csv", index=False)
    delivered_orders.to_csv(CLEANED_DIR / "delivered_orders.csv", index=False)
    refund_rows.to_csv(CLEANED_DIR / "refunds_cleaned.csv", index=False)
    cancelled_orders.to_csv(CLEANED_DIR / "cancelled_orders.csv", index=False)
    store_nights.to_csv(CLEANED_DIR / "store_nights_calendar.csv", index=False)

    delivered_orders.to_parquet(PROCESSED_DIR / "delivered_orders.parquet", index=False, compression="zstd")
    store_nights.to_parquet(PROCESSED_DIR / "store_nights_calendar.parquet", index=False, compression="zstd")
    customers_exp = customers.merge(experiment, on="customer_id", how="left")
    customers_exp.to_parquet(PROCESSED_DIR / "customers_experiment.parquet", index=False, compression="zstd")
    stores.to_parquet(PROCESSED_DIR / "stores.parquet", index=False, compression="zstd")

    # Build DuckDB database and execute sql/01_data_cleaning.sql to cross-validate SQL vs Python
    if DUCKDB_PATH.exists():
        DUCKDB_PATH.unlink()
    con = duckdb.connect(str(DUCKDB_PATH))
    sql_clean_path = SQL_DIR / "01_data_cleaning.sql"
    sql_text = sql_clean_path.read_text(encoding="utf-8").replace("{{RAW_DIR}}", RAW_DIR.as_posix())
    con.execute(sql_text)

    sql_deliv_cnt = con.execute("SELECT COUNT(*) FROM clean_delivered_orders").fetchone()[0]
    sql_all_cnt = con.execute("SELECT COUNT(*) FROM clean_orders_all").fetchone()[0]
    sql_ref_cnt = con.execute("SELECT COUNT(*) FROM clean_refunds").fetchone()[0]
    sql_night_cnt = con.execute(
        "SELECT COUNT(*) FROM clean_delivered_orders WHERE since_launch AND is_night"
    ).fetchone()[0]
    con.close()

    if sql_deliv_cnt != n_delivered_clean:
        raise AssertionError(f"SQL vs Python delivered mismatch: {sql_deliv_cnt} vs {n_delivered_clean}")
    if sql_all_cnt != n_after_test:
        raise AssertionError(f"SQL vs Python clean_all mismatch: {sql_all_cnt} vs {n_after_test}")
    if sql_ref_cnt != n_refund_rows_separated:
        raise AssertionError(f"SQL vs Python refunds mismatch: {sql_ref_cnt} vs {n_refund_rows_separated}")
    if sql_night_cnt != int((delivered_orders["since_launch"] & delivered_orders["is_night"]).sum()):
        raise AssertionError("SQL vs Python post-launch night count mismatch")

    audit = {
        "raw_orders_rows": n_raw,
        "raw_unique_order_ids": int(raw_orders["order_id"].nunique()),
        "raw_utc_rows_legacy_pos": n_raw_utc,
        "raw_ist_rows_app": n_raw_app,
        "raw_exact_full_row_duplicates": n_exact_dups_raw,
        "duplicates_removed_total": n_dups_removed,
        "duplicates_inside_test_orders": n_test_dups_inside,
        "duplicates_non_test": n_nontest_dups,
        "rows_after_dedup": n_after_dedup,
        "raw_test_rows": n_raw_test_rows,
        "unique_test_rows_removed": n_test_removed,
        "rows_after_test_removal": n_after_test,
        "cancelled_rows_separated": n_cancelled_removed,
        "refund_rows_separated": n_refund_rows_separated,
        "delivered_orders_clean": n_delivered_clean,
        "city_fixed_raw_rows": n_city_fixed_raw,
        "city_whitespace_raw_rows": n_city_whitespace_raw,
        "city_fixed_clean_real_rows": n_city_fixed_clean,
        "utc_converted_clean_real_rows": n_utc_converted_clean,
        "midnight_misclassified_raw_rows": n_midnight_flipped_raw,
        "midnight_misclassified_clean_delivered_rows": n_midnight_flipped_deliv,
        "refund_night_day_flips_if_unlinked": n_refund_night_flips,
        "refund_launch_flips_if_unlinked": n_refund_launch_flips,
        "store_nights_total": int(len(store_nights)),
        "store_nights_zero_orders": int((store_nights["night_orders"] == 0).sum()),
        "post_launch_delivered_orders": int(delivered_orders["since_launch"].sum()),
        "post_launch_night_orders": int((delivered_orders["since_launch"] & delivered_orders["is_night"]).sum()),
        "post_launch_day_orders": int((delivered_orders["since_launch"] & (~delivered_orders["is_night"])).sum()),
        "delivered_gmv_sum": round(float(delivered_orders["gmv"].sum()), 2),
        "delivered_refund_sum": round(float(delivered_orders["refund_amount"].sum()), 2),
        "delivered_net_gmv_sum": round(float(delivered_orders["net_gmv"].sum()), 2),
    }
    with open(PROCESSED_DIR / "cleaning_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit, f, indent=2)
    return audit


if __name__ == "__main__":
    summary = run_cleaning_pipeline()
    print(json.dumps(summary, indent=2))
