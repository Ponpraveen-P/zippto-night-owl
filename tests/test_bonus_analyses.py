"""Automated tests for Bonus Analyses A (Cross-Day Habit), B (Forecast), and C (Ask Data)."""

from __future__ import annotations

import json

import pytest

from src.ask_the_data import QUERY_TEMPLATES, answer_question_safely, validate_read_only_sql
from src.config import PROCESSED_DIR


def test_bonus_cross_day_habit_and_forecast_outputs() -> None:
    with open(PROCESSED_DIR / "bonus_results.json", "r", encoding="utf-8") as f:
        bonus = json.load(f)

    hab = bonus["cross_day_habit"]
    assert hab["n_night_adopters"] == 8968
    assert hab["n_non_night_users"] == 33032
    assert hab["n_night_adopters"] + hab["n_non_night_users"] == 42000
    assert hab["matched_city_pre_stratum"]["matched_post_p_value"] > 0.05

    fc = bonus["night_demand_forecast"]
    assert len(fc["historical_weekly"]) == 8
    assert len(fc["weekly_forecast_w17_w20"]) == 4
    for row in fc["weekly_forecast_w17_w20"]:
        assert row["hw_ci95_low"] <= row["hw_ci80_low"] <= row["hw_damped_forecast_orders"]
        assert row["hw_damped_forecast_orders"] <= row["hw_ci80_high"] <= row["hw_ci95_high"]


def test_ask_the_data_templates_and_sql_guardrails() -> None:
    for key, tmpl in QUERY_TEMPLATES.items():
        res = answer_question_safely(tmpl.sample_prompts[0])
        assert res["template_key"] == key
        assert len(res["result_df"]) > 0

    for unsafe in [
        "DROP TABLE order_cube",
        "DELETE FROM store_nights",
        "SELECT * FROM order_cube; DROP TABLE store_nights",
        "SELECT * FROM order_cube -- bypass",
        "UPDATE order_cube SET orders = 0",
        "INSERT INTO order_cube VALUES (1)",
        "",
    ]:
        with pytest.raises(ValueError):
            validate_read_only_sql(unsafe)
