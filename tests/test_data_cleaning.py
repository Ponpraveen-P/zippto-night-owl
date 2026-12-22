"""Automated verification tests for Day 2 data cleaning & M1 quality checks."""

from __future__ import annotations

import json

import duckdb
import pandas as pd

from src.config import CANONICAL_CITIES, CLEANED_DIR, DUCKDB_PATH, PROCESSED_DIR, RAW_DIR


def test_raw_files_preserved_and_unmodified() -> None:
    expected = {
        "orders.csv",
        "customers.csv",
        "stores.csv",
        "riders.csv",
        "experiment_assignment.csv",
        "cost_rider_by_hour.csv",
        "cost_sheet.json",
        "questions.md",
        "README.md",
    }
    actual = {p.name for p in RAW_DIR.iterdir() if p.is_file()}
    assert expected.issubset(actual)
    raw_orders = pd.read_csv(RAW_DIR / "orders.csv", usecols=["order_id"])
    assert len(raw_orders) == 340249


def test_duplicate_removal_and_waterfall_no_double_counting() -> None:
    with open(PROCESSED_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        audit = json.load(f)

    assert audit["raw_orders_rows"] == 340249
    assert audit["duplicates_removed_total"] == 3702
    assert audit["rows_after_dedup"] == 340249 - 3702
    assert audit["unique_test_rows_removed"] == 900
    assert audit["rows_after_test_removal"] == audit["rows_after_dedup"] - 900
    assert (
        audit["delivered_orders_clean"]
        + audit["refund_rows_separated"]
        + audit["cancelled_rows_separated"]
        == audit["rows_after_test_removal"]
    )

    clean_all = pd.read_csv(CLEANED_DIR / "orders_cleaned_all.csv", usecols=["order_id", "status", "is_test"])
    assert not clean_all.duplicated(subset=["order_id", "status"]).any()
    assert not clean_all["is_test"].any()

    deliv = pd.read_csv(CLEANED_DIR / "delivered_orders.csv", usecols=["order_id"])
    assert deliv["order_id"].is_unique


def test_city_normalization_and_cross_table_integrity() -> None:
    deliv = pd.read_csv(CLEANED_DIR / "delivered_orders.csv", usecols=["order_id", "city", "store_id", "rider_id", "customer_id"])
    stores = pd.read_csv(RAW_DIR / "stores.csv")
    riders = pd.read_csv(RAW_DIR / "riders.csv")
    customers = pd.read_csv(RAW_DIR / "customers.csv")

    assert set(deliv["city"].unique()) == set(CANONICAL_CITIES)
    assert (deliv["city"] == deliv["city"].str.strip()).all()

    m = (
        deliv.merge(stores[["store_id", "city"]], on="store_id", suffixes=("", "_s"))
        .merge(riders[["rider_id", "city"]], on="rider_id", suffixes=("", "_r"))
        .merge(customers[["customer_id", "city"]], on="customer_id", suffixes=("", "_c"))
    )
    assert (m["city"] == m["city_s"]).all()
    assert (m["city"] == m["city_r"]).all()
    assert (m["city"] == m["city_c"]).all()


def test_timestamp_conversion_and_night_day_classification() -> None:
    deliv = pd.read_csv(
        CLEANED_DIR / "delivered_orders.csv",
        usecols=["order_id", "created_at", "created_at_ist", "source_system", "hour_ist", "is_night", "since_launch", "night_enabled"],
    )
    assert deliv["created_at_ist"].notna().all()
    ts_ist = pd.to_datetime(deliv["created_at_ist"])
    assert (ts_ist.dt.hour == deliv["hour_ist"]).all()
    assert (deliv["is_night"] == deliv["hour_ist"].isin([0, 1, 2, 3])).all()

    # Check exact +05:30 shift on legacy_pos rows
    sample_utc = deliv.loc[deliv["source_system"] == "legacy_pos"].head(100).copy()
    utc_naive = pd.to_datetime(sample_utc["created_at"].str.replace("T", " ").str.replace("Z", ""))
    converted = pd.to_datetime(sample_utc["created_at_ist"])
    assert ((converted - utc_naive) == pd.Timedelta(hours=5, minutes=30)).all()

    # Zero night orders before launch or at non-night-enabled stores
    assert deliv.loc[~deliv["since_launch"], "is_night"].sum() == 0
    assert deliv.loc[deliv["is_night"], "night_enabled"].all()


def test_delivered_filtering_and_refund_linkage() -> None:
    deliv = pd.read_csv(
        CLEANED_DIR / "delivered_orders.csv",
        usecols=["order_id", "status", "gmv", "discount", "delivery_fee", "delivered_minutes", "refund_amount", "net_gmv"],
    )
    assert (deliv["status"] == "DELIVERED").all()
    assert deliv[["gmv", "discount", "delivery_fee", "delivered_minutes"]].notna().all().all()
    assert (deliv["gmv"] > 0).all()
    assert (deliv["discount"] >= 0).all()
    assert (deliv["refund_amount"] >= 0).all()
    assert (deliv["net_gmv"] >= -1e-6).all()

    refunds = pd.read_csv(CLEANED_DIR / "refunds_cleaned.csv", usecols=["base_order_id", "gmv"])
    assert len(refunds) == 10005
    assert refunds["base_order_id"].isin(deliv["order_id"]).all()
    assert abs((-refunds["gmv"].sum()) - deliv["refund_amount"].sum()) < 1e-4


def test_duckdb_sql_matches_python_cleaning() -> None:
    deliv = pd.read_csv(CLEANED_DIR / "delivered_orders.csv")
    sn = pd.read_csv(CLEANED_DIR / "store_nights_calendar.csv")

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    row = con.execute(
        """
        SELECT
            COUNT(*)::BIGINT,
            SUM(gmv),
            SUM(refund_amount),
            SUM(discount),
            SUM(delivery_fee),
            SUM(CASE WHEN since_launch AND is_night THEN 1 ELSE 0 END)::BIGINT
        FROM clean_delivered_orders
        """
    ).fetchone()
    sn_row = con.execute(
        "SELECT COUNT(*)::BIGINT, SUM(night_orders)::BIGINT FROM store_nights_calendar"
    ).fetchone()
    con.close()

    assert row[0] == len(deliv)
    assert abs(row[1] - deliv["gmv"].sum()) < 1e-4
    assert abs(row[2] - deliv["refund_amount"].sum()) < 1e-4
    assert abs(row[3] - deliv["discount"].sum()) < 1e-4
    assert abs(row[4] - deliv["delivery_fee"].sum()) < 1e-4
    assert row[5] == int((deliv["since_launch"] & deliv["is_night"]).sum())
    assert sn_row[0] == len(sn) == 896
    assert sn_row[1] == int(sn["night_orders"].sum()) == row[5]
