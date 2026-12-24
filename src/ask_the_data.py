"""Bonus C: Safe, Read-Only Natural-Language Analytics Interface ('Ask the Data').

Maps natural-language questions strictly to a curated set of validated,
parameterized read-only SQL templates executed against DuckDB (or dashboard cubes
when running in lightweight cloud deployment). Never executes arbitrary or
destructive user SQL.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from src.config import DUCKDB_PATH, PROJECT_ROOT

DASHBOARD_DATA_DIR = PROJECT_ROOT / "data" / "dashboard"

FORBIDDEN_SQL_PATTERN = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|COPY|EXPORT|IMPORT|PRAGMA|CALL|EXEC|GRANT|REVOKE)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class QueryTemplate:
    key: str
    title: str
    description: str
    sql: str
    sample_prompts: tuple[str, ...]


QUERY_TEMPLATES: dict[str, QueryTemplate] = {
    "night_vs_day_cm": QueryTemplate(
        key="night_vs_day_cm",
        title="Night vs. Day Unit Economics (Since Launch)",
        description="Delivered orders, Net GMV, Variable CM, Fixed Store Cost, and Full CM per order.",
        sql="""
SELECT
    day_night,
    SUM(orders)::BIGINT AS delivered_orders,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
    ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_amount) / SUM(gross_gmv), 2) AS refund_rate_pct,
    ROUND(SUM(variable_cm) / SUM(orders), 2) AS variable_cm_per_order,
    ROUND((SUM(variable_cm) - CASE WHEN day_night = 'Night' THEN 2060800.0 ELSE 0.0 END) / SUM(orders), 2) AS cm_per_order_inr
FROM order_cube
WHERE since_launch
GROUP BY day_night
ORDER BY day_night DESC
""".strip(),
        sample_prompts=(
            "Are night orders making or losing money?",
            "Compare night vs day contribution margin",
            "What is night vs day profitability and on-time rate?",
        ),
    ),
    "city_ranking_night": QueryTemplate(
        key="city_ranking_night",
        title="City-Wise Night Profitability & Net GMV Ranking",
        description="Ranks cities by Net GMV and shows night orders/store-night and CM/night order.",
        sql="""
SELECT
    o.city,
    SUM(o.orders) FILTER (WHERE o.is_night)::BIGINT AS night_orders,
    ROUND(SUM(o.orders) FILTER (WHERE o.is_night) / 224.0, 2) AS orders_per_store_night,
    ROUND(SUM(o.net_gmv), 2) AS total_net_gmv_inr,
    ROUND(SUM(o.variable_cm) FILTER (WHERE o.is_night) / SUM(o.orders) FILTER (WHERE o.is_night), 2) AS night_var_cm_per_order,
    ROUND((SUM(o.variable_cm) FILTER (WHERE o.is_night) - 515200.0) / SUM(o.orders) FILTER (WHERE o.is_night), 2) AS night_cm_per_order,
    ROUND(SUM(o.variable_cm) FILTER (WHERE o.is_night) - 515200.0, 2) AS night_cm_total_inr
FROM order_cube o
WHERE o.since_launch
GROUP BY o.city
ORDER BY night_cm_per_order ASC
""".strip(),
        sample_prompts=(
            "Which city loses the most money at night?",
            "Show city-wise net GMV and night contribution margin",
            "How is Hyderabad performing compared to Bengaluru?",
        ),
    ),
    "store_night_breakdown": QueryTemplate(
        key="store_night_breakdown",
        title="Store-Level Night Profitability (All 16 Night-Enabled Stores)",
        description="Shows store-night volume, fixed overhead share, and contribution margin for each store.",
        sql="""
SELECT
    store_id,
    city,
    COUNT(*)::INTEGER AS store_nights,
    SUM(night_orders)::INTEGER AS night_orders,
    ROUND(AVG(night_orders), 2) AS orders_per_night,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(variable_cm) / SUM(night_orders), 2) AS var_cm_per_order,
    ROUND(SUM(fixed_store_cost) / SUM(night_orders), 2) AS store_cost_per_order,
    ROUND(SUM(store_night_cm) / SUM(night_orders), 2) AS cm_per_order_inr,
    ROUND(SUM(store_night_cm), 2) AS cm_total_inr
FROM store_nights
GROUP BY store_id, city
ORDER BY cm_per_order_inr ASC
""".strip(),
        sample_prompts=(
            "Which stores are closest to breaking even at night?",
            "Show store-wise night profitability and orders per store-night",
            "List all 16 night stores performance",
        ),
    ),
    "hourly_economics": QueryTemplate(
        key="hourly_economics",
        title="Hourly Orders & Contribution Margin (00:00–23:59 IST)",
        description="Shows order volume, AOV, and contribution margin across every IST hour.",
        sql="""
SELECT
    hour_ist,
    day_night,
    SUM(orders)::BIGINT AS orders,
    ROUND(SUM(gross_gmv) / SUM(orders), 2) AS aov_inr,
    ROUND(SUM(rider_costs) / SUM(orders), 2) AS rider_cost_inr,
    ROUND(SUM(contribution_margin) / SUM(orders), 2) AS cm_per_order_inr
FROM order_cube
WHERE since_launch
GROUP BY hour_ist, day_night
ORDER BY hour_ist
""".strip(),
        sample_prompts=(
            "Which hours of the day are profitable or unprofitable?",
            "Show hourly order distribution and CM per order",
            "How many orders happen at 3 AM?",
        ),
    ),
    "experiment_summary": QueryTemplate(
        key="experiment_summary",
        title="Free-Delivery Experiment Comparison (City × Arm)",
        description="Compares Control (₹25) vs. Free Delivery (₹0) night orders, fees, and CM by city.",
        sql="""
SELECT
    o.city,
    o.experiment_group,
    u.assigned_users,
    SUM(o.night_orders)::BIGINT AS night_orders,
    ROUND(SUM(o.night_orders) * 1.0 / u.assigned_users, 4) AS night_orders_per_user,
    ROUND(SUM(o.night_var_cm) / SUM(o.night_orders), 2) AS var_cm_per_order_inr,
    ROUND(SUM(o.night_var_cm) / u.assigned_users, 2) AS var_cm_per_assigned_user_inr,
    ROUND((SUM(o.night_full_cm)) / SUM(o.night_orders), 2) AS full_cm_per_order_inr
FROM exp_city_weekly o
JOIN exp_city_users u
    ON o.city = u.city AND o.experiment_group = u.experiment_group
GROUP BY o.city, o.experiment_group, u.assigned_users
ORDER BY o.city, o.experiment_group
""".strip(),
        sample_prompts=(
            "Did free delivery increase profit or orders?",
            "Compare control vs free delivery by city",
            "How did the free-delivery experiment perform?",
        ),
    ),
    "weekly_novelty_trend": QueryTemplate(
        key="weekly_novelty_trend",
        title="Weekly Free-Delivery Lift & Novelty Decay (Weeks 9–16)",
        description="Tracks weekly night orders per assigned user and % lift over 8 post-launch weeks.",
        sql="""
WITH wk_arm AS (
    SELECT
        w.week_number,
        w.experiment_group,
        SUM(w.night_orders)::BIGINT AS night_orders,
        SUM(w.night_var_cm) AS night_var_cm,
        (SELECT SUM(assigned_users) FROM exp_city_users u WHERE u.experiment_group = w.experiment_group) AS assigned_users
    FROM exp_city_weekly w
    GROUP BY w.week_number, w.experiment_group
)
SELECT
    f.week_number,
    f.night_orders AS free_deliv_orders,
    c.night_orders AS control_orders,
    ROUND(f.night_orders * 1.0 / f.assigned_users, 4) AS free_deliv_per_user,
    ROUND(c.night_orders * 1.0 / c.assigned_users, 4) AS control_per_user,
    ROUND(100.0 * ((f.night_orders * 1.0 / f.assigned_users) - (c.night_orders * 1.0 / c.assigned_users)) / (c.night_orders * 1.0 / c.assigned_users), 2) AS pct_lift
FROM wk_arm f
JOIN wk_arm c ON f.week_number = c.week_number
WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control'
ORDER BY f.week_number
""".strip(),
        sample_prompts=(
            "Did the free delivery effect decay over time?",
            "Show weekly novelty effect from Week 9 to Week 16",
            "What happened to experiment lift in Week 16?",
        ),
    ),
    "refund_and_sla": QueryTemplate(
        key="refund_and_sla",
        title="Refund Rates & On-Time SLA by City and Time of Day",
        description="Compares refund rates (% of GMV) and on-time delivery % across Night and Day.",
        sql="""
SELECT
    city,
    day_night,
    SUM(orders)::BIGINT AS orders,
    ROUND(100.0 * SUM(on_time_orders) / SUM(orders), 2) AS on_time_pct,
    ROUND(SUM(delivered_minutes_sum) * 1.0 / SUM(orders), 2) AS avg_delivery_mins,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(100.0 * SUM(refund_amount) / SUM(gross_gmv), 2) AS refund_rate_pct
FROM order_cube
WHERE since_launch
GROUP BY city, day_night
ORDER BY day_night DESC, refund_rate_pct DESC
""".strip(),
        sample_prompts=(
            "What are the refund rates and on-time delivery rates?",
            "Why are night refunds higher than day refunds?",
            "Compare SLA and refunds by city",
        ),
    ),
}


def validate_read_only_sql(sql_text: str) -> str:
    """Strictly validate that SQL is a single read-only SELECT/WITH query."""
    stripped = sql_text.strip()
    if not stripped:
        raise ValueError("Empty SQL query rejected.")
    if ";" in stripped or "--" in stripped or "/*" in stripped:
        raise ValueError("Multi-statement SQL or comments are forbidden.")
    if FORBIDDEN_SQL_PATTERN.search(stripped):
        raise ValueError("Destructive or DDL/DML SQL keywords are forbidden.")
    if not re.match(r"^(SELECT|WITH)\b", stripped, re.IGNORECASE):
        raise ValueError("Only read-only SELECT or WITH queries are allowed.")
    return stripped


def route_question_to_template(question: str) -> QueryTemplate:
    """Deterministic keyword-scoring router mapping natural language to safe templates."""
    q = question.lower().strip()
    rules: list[tuple[str, tuple[str, ...]]] = [
        ("weekly_novelty_trend", ("novelty", "decay", "week 16", "weekly lift", "over time", "week 9")),
        ("experiment_summary", ("experiment", "free delivery", "free_delivery", "control", "waiver", "a/b", "lift")),
        ("store_night_breakdown", ("store", "sben", "shyd", "sgur", "smum", "breakeven", "break-even")),
        ("hourly_economics", ("hour", "hourly", "3 am", "2 am", "midnight", "time of day", "peak")),
        ("refund_and_sla", ("refund", "sla", "on-time", "on time", "late", "delivery time", "minutes")),
        ("city_ranking_night", ("city", "cities", "hyderabad", "gurugram", "mumbai", "bengaluru", "worst", "rank")),
        ("night_vs_day_cm", ("profit", "losing", "making money", "margin", "cm", "night vs day", "overall", "gmv")),
    ]
    best_key = "night_vs_day_cm"
    best_score = 0
    for key, keywords in rules:
        score = sum(1 for kw in keywords if kw in q)
        if score > best_score:
            best_score = score
            best_key = key
    return QUERY_TEMPLATES[best_key]


def answer_question_safely(question: str) -> dict[str, Any]:
    """Resolve question -> validated read-only SQL -> execute on in-memory DuckDB over dashboard cubes."""
    template = route_question_to_template(question)
    safe_sql = validate_read_only_sql(template.sql)

    con = duckdb.connect(":memory:")
    for tbl, fname in [
        ("order_cube", "order_cube.parquet"),
        ("store_nights", "store_nights.parquet"),
        ("exp_city_users", "exp_city_users.parquet"),
        ("exp_city_weekly", "exp_city_weekly.parquet"),
    ]:
        fpath = (DASHBOARD_DATA_DIR / fname).as_posix()
        con.execute(f"CREATE VIEW {tbl} AS SELECT * FROM read_parquet('{fpath}')")

    df = con.execute(safe_sql).df()
    con.close()

    return {
        "question": question,
        "template_key": template.key,
        "title": template.title,
        "description": template.description,
        "sql": safe_sql,
        "result_df": df,
    }
