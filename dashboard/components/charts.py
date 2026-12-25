"""All 12+ interactive Plotly visualizations for Zippto Night Owl Dashboard."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _theme_cfg(dark_mode: bool) -> dict[str, str]:
    if dark_mode:
        return {
            "template": "plotly_dark",
            "paper_bg": "rgba(17,24,39,0.0)",
            "plot_bg": "#111827",
            "font_color": "#F3F4F6",
            "grid_color": "rgba(255,255,255,0.09)",
            "night_color": "#F97316",
            "day_color": "#38BDF8",
            "pos_color": "#10B981",
            "neg_color": "#EF4444",
            "free_color": "#F59E0B",
            "ctrl_color": "#3B82F6",
        }
    return {
        "template": "plotly_white",
        "paper_bg": "rgba(255,255,255,0.0)",
        "plot_bg": "#FFFFFF",
        "font_color": "#0F172A",
        "grid_color": "rgba(15,23,42,0.09)",
        "night_color": "#EA580C",
        "day_color": "#0284C7",
        "pos_color": "#059669",
        "neg_color": "#DC2626",
        "free_color": "#D97706",
        "ctrl_color": "#2563EB",
    }


def _apply_layout(
    fig: go.Figure,
    cfg: dict[str, str],
    title: str,
    height: int = 400,
    show_legend: bool = True,
) -> go.Figure:
    fig.update_layout(
        template=cfg["template"],
        title=dict(
            text=title,
            x=0.0,
            xanchor="left",
            y=0.97,
            yanchor="top",
            font=dict(size=13.5, color=cfg["font_color"]),
        ),
        paper_bgcolor=cfg["paper_bg"],
        plot_bgcolor=cfg["plot_bg"],
        font=dict(color=cfg["font_color"], size=11.5, family="Inter, Segoe UI, sans-serif"),
        height=height,
        margin=dict(l=48, r=32, t=72, b=72 if show_legend else 48),
        showlegend=show_legend,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.18,
            xanchor="center",
            x=0.5,
            font=dict(size=11, color=cfg["font_color"]),
        ),
    )
    fig.update_xaxes(
        gridcolor=cfg["grid_color"],
        tickfont=dict(color=cfg["font_color"]),
        title_font=dict(color=cfg["font_color"]),
        automargin=True,
    )
    fig.update_yaxes(
        gridcolor=cfg["grid_color"],
        tickfont=dict(color=cfg["font_color"]),
        title_font=dict(color=cfg["font_color"]),
        automargin=True,
    )
    # Also ensure subplot annotation titles use the exact high-contrast font color
    for ann in fig.layout.annotations:
        ann.font.color = cfg["font_color"]
        ann.font.size = 12
    return fig


def chart_1_night_vs_day(nd_df: pd.DataFrame, dark: bool) -> go.Figure:
    """1. Night vs Day performance comparison across key unit metrics."""
    cfg = _theme_cfg(dark)
    if nd_df.empty:
        return go.Figure()
    metrics = [
        ("aov", "AOV (₹)"),
        ("var_cm_per_order", "Variable CM (₹)"),
        ("cm_per_order", "Full CM (₹)"),
    ]
    fig = go.Figure()
    all_vals = []
    for dn, color in [("Night", cfg["night_color"]), ("Day", cfg["day_color"])]:
        sub = nd_df[nd_df["day_night"] == dn]
        if sub.empty:
            continue
        r = sub.iloc[0]
        vals = [float(r[col]) for col, _ in metrics]
        all_vals.extend(vals)
        fig.add_trace(
            go.Bar(
                name=dn,
                x=[lbl for _, lbl in metrics],
                y=vals,
                marker_color=color,
                text=[f"₹{v:,.1f}" for v in vals],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=11),
                cliponaxis=False,
            )
        )
    fig.add_hline(y=0, line_width=1, line_color=cfg["font_color"])
    if all_vals:
        lo, hi = min(0.0, min(all_vals)), max(all_vals)
        fig.update_yaxes(range=[lo * 1.25 - 15, hi * 1.18])
    fig.update_layout(barmode="group")
    return _apply_layout(fig, cfg, "1. Night vs. Day Unit Economics (₹ / Order)")


def chart_2_city_net_gmv(city_df: pd.DataFrame, dark: bool) -> go.Figure:
    """2. City-wise Net GMV ranking."""
    cfg = _theme_cfg(dark)
    if city_df.empty:
        return go.Figure()
    df_s = city_df.sort_values("net_gmv", ascending=True)
    x_vals = df_s["net_gmv"] / 1e6
    fig = go.Figure(
        go.Bar(
            x=x_vals,
            y=df_s["city"],
            orientation="h",
            marker_color=cfg["day_color"],
            text=[f"₹{v/1e6:,.2f}M ({int(o):,})" for v, o in zip(df_s["net_gmv"], df_s["orders"])],
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=11),
            cliponaxis=False,
            hovertemplate="<b>%{y}</b><br>Net GMV: ₹%{x:.2f}M<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Net GMV (INR Millions)", range=[0, float(x_vals.max()) * 1.38])
    return _apply_layout(fig, cfg, "2. City-Wise Net GMV Ranking", show_legend=False)


def chart_3_city_cm(city_dn_df: pd.DataFrame, dark: bool) -> go.Figure:
    """3. City-wise contribution margin per order (Night vs Day)."""
    cfg = _theme_cfg(dark)
    if city_dn_df.empty:
        return go.Figure()
    fig = go.Figure()
    all_vals = []
    for dn, color in [("Night", cfg["night_color"]), ("Day", cfg["day_color"])]:
        sub = city_dn_df[city_dn_df["day_night"] == dn].sort_values("cm_per_order")
        if sub.empty:
            continue
        vals = sub["cm_per_order"].tolist()
        all_vals.extend(vals)
        fig.add_trace(
            go.Bar(
                name=dn,
                x=sub["city"],
                y=vals,
                marker_color=color,
                text=[f"₹{v:,.1f}" for v in vals],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
            )
        )
    fig.add_hline(y=0, line_width=1, line_color=cfg["font_color"])
    if all_vals:
        lo, hi = min(0.0, min(all_vals)), max(0.0, max(all_vals))
        fig.update_yaxes(title_text="CM / Order (₹)", range=[lo * 1.25 - 5, hi * 1.22 + 5])
    fig.update_layout(barmode="group")
    return _apply_layout(fig, cfg, "3. City-Wise Contribution Margin (Night vs. Day)")


def chart_4_hourly_orders(hourly_df: pd.DataFrame, dark: bool) -> go.Figure:
    """4. Hourly order distribution (00-23 IST)."""
    cfg = _theme_cfg(dark)
    if hourly_df.empty:
        return go.Figure()
    colors = [cfg["night_color"] if dn == "Night" else cfg["day_color"] for dn in hourly_df["day_night"]]
    fig = go.Figure(
        go.Bar(
            x=hourly_df["hour_ist"],
            y=hourly_df["orders"],
            marker_color=colors,
            hovertemplate="Hour %{x:02d}:00 IST<br>Orders: %{y:,}<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Order Hour (IST)", dtick=2)
    fig.update_yaxes(title_text="Delivered Orders")
    return _apply_layout(fig, cfg, "4. Hourly Orders (Orange = Night 00–03 IST)", show_legend=False)


def chart_5_hourly_cm(hourly_df: pd.DataFrame, dark: bool) -> go.Figure:
    """5. Hourly contribution margin per order (00-23 IST)."""
    cfg = _theme_cfg(dark)
    if hourly_df.empty:
        return go.Figure()
    colors = [cfg["neg_color"] if v < 0 else cfg["pos_color"] for v in hourly_df["cm_per_order"]]
    fig = go.Figure(
        go.Bar(
            x=hourly_df["hour_ist"],
            y=hourly_df["cm_per_order"],
            marker_color=colors,
            hovertemplate="Hour %{x:02d}:00 IST<br>CM/Order: ₹%{y:.2f}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_width=1, line_color=cfg["font_color"])
    fig.update_xaxes(title_text="Order Hour (IST)", dtick=2)
    fig.update_yaxes(title_text="CM / Order (₹)")
    return _apply_layout(fig, cfg, "5. Hourly Contribution Margin (00–23 IST)", show_legend=False)


def chart_6_weekly_demand(weekly_df: pd.DataFrame, dark: bool) -> go.Figure:
    """6. Weekly night demand trend (plus day demand context)."""
    cfg = _theme_cfg(dark)
    if weekly_df.empty:
        return go.Figure()
    night_w = weekly_df[weekly_df["day_night"] == "Night"].sort_values("week_number")
    day_w = weekly_df[weekly_df["day_night"] == "Day"].sort_values("week_number")
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    if not night_w.empty:
        fig.add_trace(
            go.Bar(
                x=night_w["week_number"],
                y=night_w["orders"],
                name="Night Orders",
                marker_color=cfg["night_color"],
                text=night_w["orders"],
                texttemplate="%{text:,}",
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10),
                cliponaxis=False,
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=night_w["week_number"],
                y=night_w["cm_per_order"],
                name="Night CM / Order (₹)",
                mode="lines+markers",
                line=dict(color=cfg["neg_color"], width=2.5),
            ),
            secondary_y=True,
        )
        fig.update_yaxes(range=[0, float(night_w["orders"].max()) * 1.22], secondary_y=False)
    elif not day_w.empty:
        fig.add_trace(
            go.Bar(
                x=day_w["week_number"],
                y=day_w["orders"],
                name="Day Orders",
                marker_color=cfg["day_color"],
            ),
            secondary_y=False,
        )
    fig.update_xaxes(title_text="Study Week (Week 9 = Launch)", dtick=1)
    fig.update_yaxes(title_text="Night Orders", secondary_y=False)
    fig.update_yaxes(title_text="Night CM / Order (₹)", secondary_y=True)
    return _apply_layout(fig, cfg, "6. Weekly Night Demand & Unit Margin Trend")


def chart_7_ontime_performance(city_dn_df: pd.DataFrame, dark: bool) -> go.Figure:
    """7. Night vs Day on-time delivery percentage by city."""
    cfg = _theme_cfg(dark)
    if city_dn_df.empty:
        return go.Figure()
    fig = go.Figure()
    for dn, color in [("Night", cfg["night_color"]), ("Day", cfg["day_color"])]:
        sub = city_dn_df[city_dn_df["day_night"] == dn].sort_values("city")
        if sub.empty:
            continue
        fig.add_trace(
            go.Bar(
                name=f"{dn} On-Time %",
                x=sub["city"],
                y=sub["on_time_pct"],
                marker_color=color,
                text=[f"{v:.1f}%" for v in sub["on_time_pct"]],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
            )
        )
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="On-Time Delivery (%)", range=[0, 102])
    return _apply_layout(fig, cfg, "7. Night vs. Day On-Time SLA (%) by City")


def chart_8_repeat_customers(repeat_dist: pd.DataFrame, repeat_city: pd.DataFrame, dark: bool) -> go.Figure:
    """8. Repeat customer analysis (frequency bucket + city repeat rate)."""
    cfg = _theme_cfg(dark)
    if repeat_dist.empty:
        return go.Figure()
    fig = make_subplots(
        rows=1,
        cols=2,
        horizontal_spacing=0.12,
        subplot_titles=("Night Orders per Customer", "Night Repeat Rate (≥2 Orders) by City"),
    )
    order_map = {"1 Order": 1, "2 Orders": 2, "3 Orders": 3, "4 Orders": 4, "5+ Orders": 5}
    rd = repeat_dist.assign(_o=repeat_dist["bucket"].map(order_map)).sort_values("_o")
    fig.add_trace(
        go.Bar(
            x=rd["bucket"],
            y=rd["customers"],
            marker_color=cfg["night_color"],
            text=rd["customers"],
            texttemplate="%{text:,}",
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=10.5),
            cliponaxis=False,
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.update_yaxes(range=[0, float(rd["customers"].max()) * 1.2], row=1, col=1)
    if not repeat_city.empty:
        rc = repeat_city.sort_values("repeat_rate_pct", ascending=False)
        fig.add_trace(
            go.Bar(
                x=rc["city"],
                y=rc["repeat_rate_pct"],
                marker_color=cfg["pos_color"],
                text=[f"{v:.1f}%" for v in rc["repeat_rate_pct"]],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
                showlegend=False,
            ),
            row=1,
            col=2,
        )
        fig.update_yaxes(range=[0, 108], row=1, col=2)
    return _apply_layout(fig, cfg, "8. Night Repeat Customer Behavior & Frequency Distribution", height=390, show_legend=False)


def chart_9_refund_analysis(city_dn_df: pd.DataFrame, dark: bool) -> go.Figure:
    """9. Refund rate analysis (Night vs Day by city)."""
    cfg = _theme_cfg(dark)
    if city_dn_df.empty:
        return go.Figure()
    fig = go.Figure()
    max_r = 0.0
    for dn, color in [("Night", cfg["neg_color"]), ("Day", cfg["day_color"])]:
        sub = city_dn_df[city_dn_df["day_night"] == dn].sort_values("city")
        if sub.empty:
            continue
        max_r = max(max_r, float(sub["refund_rate_pct"].max()))
        fig.add_trace(
            go.Bar(
                name=f"{dn} Refund %",
                x=sub["city"],
                y=sub["refund_rate_pct"],
                marker_color=color,
                text=[f"{v:.2f}%" for v in sub["refund_rate_pct"]],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
            )
        )
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Refunded GMV (% of GMV)", range=[0, max(3.5, max_r * 1.25)])
    return _apply_layout(fig, cfg, "9. Refund Rate (% of GMV): Night vs. Day")


def chart_10_experiment_comparison(exp_grp_df: pd.DataFrame, dark: bool) -> go.Figure:
    """10. Free-delivery experiment comparison (Orders/User vs Variable CM/User)."""
    cfg = _theme_cfg(dark)
    if exp_grp_df.empty:
        return go.Figure()
    fig = make_subplots(
        rows=1,
        cols=2,
        horizontal_spacing=0.18,
        subplot_titles=("Night Orders / User", "Night Var CM / User (₹)"),
    )
    for _, r in exp_grp_df.sort_values("experiment_group").iterrows():
        grp = r["experiment_group"]
        color = cfg["free_color"] if grp == "free_delivery" else cfg["ctrl_color"]
        lbl = "Free (₹0)" if grp == "free_delivery" else "Control (₹25)"
        fig.add_trace(
            go.Bar(
                x=[lbl],
                y=[r["night_orders_per_user"]],
                name=lbl,
                marker_color=color,
                text=[f"{r['night_orders_per_user']:.4f}"],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
                showlegend=True,
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Bar(
                x=[lbl],
                y=[r["night_var_cm_per_user"]],
                name=lbl,
                marker_color=color,
                text=[f"₹{r['night_var_cm_per_user']:.2f}"],
                textposition="outside",
                textfont=dict(color=cfg["font_color"], size=10.5),
                cliponaxis=False,
                showlegend=False,
            ),
            row=1,
            col=2,
        )
    fig.update_yaxes(range=[0, float(exp_grp_df["night_orders_per_user"].max()) * 1.24], row=1, col=1)
    fig.update_yaxes(range=[0, float(exp_grp_df["night_var_cm_per_user"].max()) * 1.24], row=1, col=2)
    return _apply_layout(fig, cfg, "10. Free-Delivery Experiment: Lift vs. Profit", height=400)


def chart_11_weekly_treatment_effect(exp_wk_df: pd.DataFrame, m4_exp: dict, full_slice: bool, dark: bool) -> go.Figure:
    """11. Weekly treatment effect trend (% lift across Weeks 9-16)."""
    cfg = _theme_cfg(dark)
    if full_slice and "weekly_novelty" in m4_exp:
        wdf = pd.DataFrame(m4_exp["weekly_novelty"])
        err_hi = 100.0 * (wdf["ci_95_high"] - wdf["abs_lift_orders_per_user"]) / wdf["control_orders_per_user"]
        err_lo = 100.0 * (wdf["abs_lift_orders_per_user"] - wdf["ci_95_low"]) / wdf["control_orders_per_user"]
        fig = go.Figure(
            go.Scatter(
                x=wdf["week_number"],
                y=wdf["pct_lift_orders_per_user"],
                mode="lines+markers+text",
                line=dict(color=cfg["neg_color"], width=2.8),
                marker=dict(size=9),
                text=[f"{v:+.1f}%" for v in wdf["pct_lift_orders_per_user"]],
                textposition="top center",
                textfont=dict(color=cfg["font_color"], size=10),
                error_y=dict(type="data", symmetric=False, array=err_hi, arrayminus=err_lo),
                name="Weekly % Lift (±95% CI)",
            )
        )
    elif not exp_wk_df.empty:
        piv = exp_wk_df.pivot(index="week_number", columns="experiment_group", values="night_orders_per_user")
        if "free_delivery" not in piv.columns or "control" not in piv.columns:
            return go.Figure()
        lift = 100.0 * (piv["free_delivery"] - piv["control"]) / piv["control"]
        fig = go.Figure(
            go.Scatter(
                x=lift.index,
                y=lift.values,
                mode="lines+markers+text",
                line=dict(color=cfg["neg_color"], width=2.8),
                text=[f"{v:+.1f}%" for v in lift.values],
                textposition="top center",
                textfont=dict(color=cfg["font_color"], size=10),
                name="Weekly % Lift (Filtered City)",
            )
        )
    else:
        return go.Figure()

    fig.add_hline(y=0, line_width=1, line_dash="dash", line_color=cfg["font_color"])
    fig.update_xaxes(title_text="Week Number (Week 9 = Launch)", dtick=1)
    fig.update_yaxes(title_text="Night Orders / User Lift (%)")
    return _apply_layout(fig, cfg, "11. Weekly Novelty Decay (Week 9 → Week 16)", height=400)


def chart_12_store_night_profitability(store_df: pd.DataFrame, dark: bool) -> go.Figure:
    """12. Store-night cost and profitability analysis across all 16 night-enabled stores."""
    cfg = _theme_cfg(dark)
    if store_df.empty:
        return go.Figure()
    df_s = store_df.sort_values("cm_per_order", ascending=True)
    colors = [cfg["neg_color"] if v < 0 else cfg["pos_color"] for v in df_s["cm_per_order"]]
    fig = make_subplots(
        rows=1,
        cols=2,
        shared_yaxes=True,
        horizontal_spacing=0.08,
        subplot_titles=("Night CM / Order by Store (₹)", "Orders / Store-Night vs. Breakeven (~50)"),
    )
    fig.add_trace(
        go.Bar(
            x=df_s["cm_per_order"],
            y=df_s["store_id"],
            orientation="h",
            marker_color=colors,
            text=[f"₹{v:,.1f}" for v in df_s["cm_per_order"]],
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=10),
            cliponaxis=False,
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Bar(
            x=df_s["orders_per_store_night"],
            y=df_s["store_id"],
            orientation="h",
            marker_color=cfg["day_color"],
            text=[f"{v:.1f}/night" for v in df_s["orders_per_store_night"]],
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=10),
            cliponaxis=False,
            showlegend=False,
        ),
        row=1,
        col=2,
    )
    min_cm = float(df_s["cm_per_order"].min())
    max_cm = max(10.0, float(df_s["cm_per_order"].max()))
    fig.update_xaxes(range=[min_cm * 1.28 - 5, max_cm * 1.25], row=1, col=1)
    fig.update_xaxes(range=[0, float(df_s["orders_per_store_night"].max()) * 1.32], row=1, col=2)
    fig.add_vline(x=0, line_width=1, line_color=cfg["font_color"], row=1, col=1)
    fig.add_vline(x=50.1, line_width=1.5, line_dash="dash", line_color=cfg["free_color"], row=1, col=2)
    return _apply_layout(fig, cfg, "12. Store-Night Cost & Profitability (16 Night-Enabled Stores)", height=530, show_legend=False)


def chart_store_daily_drilldown(sn_df: pd.DataFrame, store_label: str, dark: bool) -> go.Figure:
    """56-night daily orders and contribution margin trajectory for selected city/store."""
    cfg = _theme_cfg(dark)
    if sn_df.empty:
        return go.Figure()
    daily = (
        sn_df.groupby("order_date_ist", as_index=False)
        .agg(night_orders=("night_orders", "sum"), store_night_cm=("store_night_cm", "sum"))
        .sort_values("order_date_ist")
    )
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            x=daily["order_date_ist"],
            y=daily["night_orders"],
            name="Night Orders / Day",
            marker_color=cfg["night_color"],
            opacity=0.82,
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=daily["order_date_ist"],
            y=daily["store_night_cm"],
            name="Daily Store CM (₹)",
            mode="lines",
            line=dict(color=cfg["neg_color"], width=2.2),
        ),
        secondary_y=True,
    )
    fig.add_hline(y=0, line_width=1, line_dash="dot", line_color=cfg["font_color"], secondary_y=True)
    fig.update_yaxes(title_text="Night Orders", secondary_y=False)
    fig.update_yaxes(title_text="Daily CM (₹)", secondary_y=True)
    return _apply_layout(fig, cfg, f"Daily Night Volume & CM — {store_label}", height=360)


def chart_habit_tiers(tier_df: pd.DataFrame, dark: bool) -> go.Figure:
    """Bonus A chart: Pre-launch vs. Post-launch daytime orders by night frequency tier."""
    cfg = _theme_cfg(dark)
    if tier_df.empty:
        return go.Figure()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Pre-Launch (W1–W8)",
            x=tier_df["Night Frequency Tier"],
            y=tier_df["Pre-Launch Day Orders"],
            marker_color=cfg["ctrl_color"],
            text=[f"{v:.2f}" for v in tier_df["Pre-Launch Day Orders"]],
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=10.5),
            cliponaxis=False,
        )
    )
    fig.add_trace(
        go.Bar(
            name="Post-Launch (W9–W16)",
            x=tier_df["Night Frequency Tier"],
            y=tier_df["Post-Launch Day Orders"],
            marker_color=cfg["pos_color"],
            text=[f"{v:.2f}" for v in tier_df["Post-Launch Day Orders"]],
            textposition="outside",
            textfont=dict(color=cfg["font_color"], size=10.5),
            cliponaxis=False,
        )
    )
    fig.update_layout(barmode="group")
    fig.update_yaxes(title_text="Mean Day Orders / User", range=[0, 4.4])
    return _apply_layout(fig, cfg, "Bonus A: Daytime Orders by Night Tier", height=370)
