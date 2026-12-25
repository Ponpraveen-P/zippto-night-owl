"""ZIPPTO NIGHT OWL — Night Operations & Unit Economics Intelligence Dashboard (M5)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
    chart_habit_tiers,
    chart_store_daily_drilldown,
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
from src.ask_the_data import QUERY_TEMPLATES, answer_question_safely

st.set_page_config(
    page_title="Zippto Night Owl | Night Operations & Unit Economics Intelligence",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def get_bundle():
    return load_dashboard_bundle()


def inject_theme_css(dark_mode: bool) -> None:
    if dark_mode:
        bg = "#0B1120"
        sidebar_bg = "#0F172A"
        surface = "#111827"
        input_bg = "#1E293B"
        border = "#334155"
        text = "#F8FAFC"
        muted = "#94A3B8"
        accent = "#F97316"
        callout_bg = "rgba(234, 88, 12, 0.14)"
    else:
        bg = "#F8FAFC"
        sidebar_bg = "#F1F5F9"
        surface = "#FFFFFF"
        input_bg = "#FFFFFF"
        border = "#CBD5E1"
        text = "#0F172A"
        muted = "#475569"
        accent = "#EA580C"
        callout_bg = "#FFF7ED"

    st.markdown(
        f"""
        <style>
        .stApp, [data-testid="stHeader"] {{
            background-color: {bg};
            color: {text};
        }}
        [data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid {border};
        }}
        [data-testid="stSidebar"] * {{
            color: {text};
        }}
        [data-testid="stSidebar"] [data-baseweb="select"] > div,
        [data-testid="stSidebar"] [data-baseweb="input"] > div,
        [data-testid="stAppViewContainer"] [data-baseweb="select"] > div,
        [data-testid="stAppViewContainer"] [data-baseweb="input"] > div {{
            background-color: {input_bg} !important;
            color: {text} !important;
            border-color: {border} !important;
        }}
        [data-testid="stSidebar"] svg,
        [data-testid="stAppViewContainer"] [data-baseweb="select"] svg {{
            fill: {text} !important;
            color: {text} !important;
        }}
        [data-testid="stSidebar"] span[data-baseweb="tag"] {{
            background-color: {accent} !important;
            color: #FFFFFF !important;
            font-size: 0.72rem !important;
        }}
        [data-testid="stSidebar"] span[data-baseweb="tag"] span {{
            color: #FFFFFF !important;
        }}
        button[data-baseweb="tab"] {{
            color: {muted} !important;
            font-weight: 600;
            font-size: 0.9rem;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: {accent} !important;
            border-bottom-color: {accent} !important;
        }}
        .kpi-card {{
            background-color: {surface};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 13px 14px;
            min-height: 118px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.06);
            margin-bottom: 10px;
        }}
        .kpi-label {{
            font-size: 0.69rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.02em;
            color: {muted};
            margin-bottom: 5px;
            line-height: 1.25;
        }}
        .kpi-value {{
            font-size: 1.32rem;
            font-weight: 700;
            color: {text};
            line-height: 1.2;
            white-space: nowrap;
        }}
        .kpi-sub {{
            font-size: 0.73rem;
            color: {muted};
            margin-top: 6px;
            line-height: 1.3;
        }}
        .hero-banner {{
            background: linear-gradient(90deg, {surface}, {bg});
            border-left: 5px solid {accent};
            border-radius: 10px;
            padding: 14px 18px;
            border-top: 1px solid {border};
            border-right: 1px solid {border};
            border-bottom: 1px solid {border};
            margin-bottom: 14px;
        }}
        .decision-banner {{
            background-color: {callout_bg};
            border: 1px solid {accent};
            border-radius: 10px;
            padding: 12px 16px;
            margin-bottom: 14px;
            color: {text};
            font-size: 0.89rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    bundle = get_bundle()
    order_cube = bundle["order_cube"]
    night_cust = bundle["night_cust"]
    store_nights = bundle["store_nights"]
    exp_city_users = bundle["exp_city_users"]
    exp_city_weekly = bundle["exp_city_weekly"]
    cleaning_audit = bundle["cleaning_audit"]
    m2_m3 = bundle["m2_m3"]
    m4_exp = bundle["m4_exp"]

    # Sidebar Theme & 6 Required Filters
    with st.sidebar:
        st.markdown("### Appearance & Scope")
        dark_mode = st.toggle("Dark Theme", value=False)
        inject_theme_css(dark_mode)

        period_preset = st.radio(
            "Analysis Window",
            options=["Since Launch (Weeks 9–16)", "All 16 Weeks (Weeks 1–16)", "Custom Weeks"],
            index=0,
            help="Night delivery launched in Week 9 (28 Sept 2026, 00:00 IST). Default matches post-launch KPIs.",
        )
        all_weeks = sorted(order_cube["week_number"].unique().tolist())
        if period_preset == "Since Launch (Weeks 9–16)":
            sel_weeks = tuple(w for w in all_weeks if w >= 9)
        elif period_preset == "All 16 Weeks (Weeks 1–16)":
            sel_weeks = tuple(all_weeks)
        else:
            picked = st.multiselect("Week(s)", options=all_weeks, default=[w for w in all_weeks if w >= 9])
            sel_weeks = tuple(picked) if picked else tuple(all_weeks)

        st.markdown("### Analytical Filters")
        all_cities = sorted(order_cube["city"].unique().tolist())
        sel_cities = tuple(st.multiselect("City", options=all_cities, default=all_cities) or all_cities)

        avail_stores = sorted(order_cube.loc[order_cube["city"].isin(sel_cities), "store_id"].unique().tolist())
        sel_stores = tuple(st.multiselect("Store", options=avail_stores, default=avail_stores) or avail_stores)

        sel_dn = tuple(
            st.multiselect("Night / Day", options=["Night", "Day"], default=["Night", "Day"]) or ["Night", "Day"]
        )

        avail_bands = [b for b in HOUR_BAND_ORDER if b in order_cube["hour_band"].unique()]
        sel_bands = tuple(st.multiselect("Hour Band (IST)", options=avail_bands, default=avail_bands) or avail_bands)

        all_exp = sorted(order_cube["experiment_group"].unique().tolist())
        sel_exp = tuple(st.multiselect("Experiment Group", options=all_exp, default=all_exp) or all_exp)

        st.markdown("---")
        st.caption("Single Source of Truth: Cleaned DuckDB / Parquet cubes reconciled 100% with SQL reports.")

    fs = FilterState(
        cities=sel_cities,
        stores=sel_stores,
        weeks=sel_weeks,
        day_night=sel_dn,
        hour_bands=sel_bands,
        experiment_groups=sel_exp,
    )

    f_orders = apply_order_filters(order_cube, fs)
    f_sn = apply_store_night_filters(store_nights, fs)
    kpis = compute_kpis(f_orders, f_sn, night_cust, fs)
    aggs = build_filtered_aggregates(f_orders, f_sn, night_cust, exp_city_users, exp_city_weekly, fs)

    # Header Banner
    st.markdown(
        f"""
        <div class="hero-banner">
            <h2 style="margin:0;">ZIPPTO NIGHT OWL</h2>
            <p style="margin:4px 0 0 0; opacity:0.85;">
                <strong>Night Operations &amp; Unit Economics Intelligence</strong> ·
                Active Filter: Weeks {min(sel_weeks)}–{max(sel_weeks)} · Cities: {len(sel_cities)} ·
                Stores: {len(sel_stores)} · Arms: {', '.join(sel_exp)}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 8 Required KPI Cards (2 rows of 4)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Total Delivered Orders",
            f"{kpis['total_orders']:,}",
            f"Night: {kpis['night_orders']:,} · Day: {kpis['day_orders']:,} (16-wk: {cleaning_audit['delivered_orders_clean']:,})",
        )
    with c2:
        render_kpi_card(
            "Net GMV",
            f"₹{kpis['net_gmv']/1e6:,.2f}M",
            f"Gross ₹{kpis['gross_gmv']/1e6:,.2f}M − Refunds ₹{kpis['refund_amount']/1e3:,.1f}K",
        )
    with c3:
        naov_txt = f"₹{kpis['night_aov']:,.2f}" if kpis["night_aov"] is not None else "N/A"
        daov_txt = f"₹{kpis['day_aov']:,.2f}" if kpis["day_aov"] is not None else "N/A"
        render_kpi_card(
            "Average Order Value",
            f"₹{kpis['aov']:,.2f}",
            f"Night: {naov_txt} · Day: {daov_txt}",
        )
    with c4:
        ncm_txt = f"₹{kpis['night_cm_per_order']:,.2f}" if kpis["night_cm_per_order"] is not None else "N/A"
        dcm_txt = f"₹{kpis['day_cm_per_order']:,.2f}" if kpis["day_cm_per_order"] is not None else "N/A"
        render_kpi_card(
            "Contrib. Margin / Order",
            f"₹{kpis['cm_per_order']:,.2f}",
            f"Night: {ncm_txt} · Day: {dcm_txt}",
        )

    c5, c6, c7, c8 = st.columns(4)
    with c5:
        render_kpi_card(
            "Night Order Share",
            f"{kpis['night_share_pct']:.2f}%",
            "00:00–03:59 IST share of delivered orders",
        )
    with c6:
        rep_val = f"{kpis['night_repeat_rate_pct']:.2f}%" if kpis["night_repeat_rate_pct"] is not None else "N/A"
        render_kpi_card(
            "Night Repeat Rate",
            rep_val,
            f"{kpis['night_users_2plus']:,} repeat / {kpis['night_users_1plus']:,} night users",
        )
    with c7:
        not_txt = f"{kpis['night_ontime_pct']:.2f}%" if kpis["night_ontime_pct"] is not None else "N/A"
        dot_txt = f"{kpis['day_ontime_pct']:.2f}%" if kpis["day_ontime_pct"] is not None else "N/A"
        render_kpi_card(
            "On-Time Delivery %",
            f"{kpis['on_time_pct']:.2f}%",
            f"Night: {not_txt} · Day: {dot_txt}",
        )
    with c8:
        nref_txt = f"{kpis['night_refund_pct']:.2f}%" if kpis["night_refund_pct"] is not None else "N/A"
        dref_txt = f"{kpis['day_refund_pct']:.2f}%" if kpis["day_refund_pct"] is not None else "N/A"
        render_kpi_card(
            "Refund Rate",
            f"{kpis['refund_rate_pct']:.2f}%",
            f"Night: {nref_txt} · Day: {dref_txt}",
        )

    # Tabs organizing all 12 charts, drill-downs, simulator, methodology & bonuses
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Overview & Margins",
        "Operations & Stores",
        "Experiment & Simulator",
        "Methodology & SQL",
        "Bonuses & Ask Data",
    ])

    with tab1:
        st.markdown(
            """
            <div class="decision-banner">
                <strong>CFO Strategic Verdict — MODIFY &amp; RESTRUCTURE:</strong>
                Night orders lose <strong>-₹24.36/order</strong> (-₹714.9K total) overall, yet generate
                <strong>+₹45.87/order Variable CM</strong>. Under paid delivery (₹25), <strong>Bengaluru (+₹7.57/order)</strong>
                and <strong>Mumbai (+₹1.33/order)</strong> are already profitable. Terminate the ₹0 subsidy immediately and
                consolidate/pause sub-scale <strong>Hyderabad (-₹54.67)</strong> and <strong>Gurugram (-₹53.49)</strong>.
            </div>
            """,
            unsafe_allow_html=True,
        )
        r1c1, r1c2 = st.columns(2)
        with r1c1:
            st.plotly_chart(chart_1_night_vs_day(aggs["night_vs_day"], dark_mode), width="stretch", theme=None)
        with r1c2:
            st.plotly_chart(chart_2_city_net_gmv(aggs["city_all"], dark_mode), width="stretch", theme=None)

        r2c1, r2c2 = st.columns(2)
        with r2c1:
            st.plotly_chart(chart_3_city_cm(aggs["city_dn"], dark_mode), width="stretch", theme=None)
        with r2c2:
            st.plotly_chart(chart_6_weekly_demand(aggs["weekly"], dark_mode), width="stretch", theme=None)

        r3c1, r3c2 = st.columns(2)
        with r3c1:
            st.plotly_chart(chart_4_hourly_orders(aggs["hourly"], dark_mode), width="stretch", theme=None)
        with r3c2:
            st.plotly_chart(chart_5_hourly_cm(aggs["hourly"], dark_mode), width="stretch", theme=None)

    with tab2:
        o1, o2 = st.columns(2)
        with o1:
            st.plotly_chart(chart_7_ontime_performance(aggs["city_dn"], dark_mode), width="stretch", theme=None)
        with o2:
            st.plotly_chart(chart_9_refund_analysis(aggs["city_dn"], dark_mode), width="stretch", theme=None)

        st.plotly_chart(
            chart_8_repeat_customers(aggs["repeat_dist"], aggs["repeat_city"], dark_mode),
            width="stretch",
            theme=None,
        )

        st.plotly_chart(
            chart_12_store_night_profitability(aggs["store_prof"], dark_mode),
            width="stretch",
            theme=None,
        )

        st.subheader("Interactive City → Store → Daily Night Drill-Down")
        if not aggs["store_prof"].empty:
            d_col1, d_col2 = st.columns(2)
            with d_col1:
                drill_city = st.selectbox("Filter Night Stores by City", options=["All Cities"] + list(sel_cities))
            drill_df = aggs["store_prof"].copy()
            if drill_city != "All Cities":
                drill_df = drill_df[drill_df["city"] == drill_city]
            with d_col2:
                store_opts = ["All Selected Stores"] + sorted(drill_df["store_id"].unique().tolist())
                drill_store = st.selectbox("Inspect Specific Store (56-Night Trend)", options=store_opts)

            sn_sub = f_sn.copy()
            if drill_city != "All Cities":
                sn_sub = sn_sub[sn_sub["city"] == drill_city]
            if drill_store != "All Selected Stores":
                sn_sub = sn_sub[sn_sub["store_id"] == drill_store]
            label_str = drill_store if drill_store != "All Selected Stores" else drill_city
            st.plotly_chart(chart_store_daily_drilldown(sn_sub, label_str, dark_mode), width="stretch", theme=None)

            st.dataframe(
                drill_df.style.format({
                    "night_orders": "{:,.0f}",
                    "store_nights": "{:,.0f}",
                    "orders_per_store_night": "{:.2f}",
                    "net_gmv": "₹{:,.2f}",
                    "variable_cm": "₹{:,.2f}",
                    "store_costs": "₹{:,.2f}",
                    "var_cm_per_order": "₹{:.2f}",
                    "cm_per_order": "₹{:.2f}",
                    "cm_total": "₹{:,.2f}",
                }),
                width="stretch",
            )
            st.download_button(
                "Download Store-Night Table (CSV)",
                data=drill_df.to_csv(index=False).encode("utf-8"),
                file_name="zippto_store_night_drilldown.csv",
                mime="text/csv",
            )
        else:
            st.info("Select 'Night' and post-launch weeks (9–16) to inspect night-enabled store profitability.")

    with tab3:
        e1, e2 = st.columns(2)
        full_post_slice = (
            set(sel_cities) == set(all_cities)
            and tuple(sorted(sel_weeks)) == tuple(w for w in all_weeks if w >= 9)
        )
        with e1:
            st.plotly_chart(chart_10_experiment_comparison(aggs["exp_grp"], dark_mode), width="stretch", theme=None)
        with e2:
            st.plotly_chart(
                chart_11_weekly_treatment_effect(aggs["exp_wk"], m4_exp, full_post_slice, dark_mode),
                width="stretch",
                theme=None,
            )

        st.subheader("Experiment Statistical Summary & Causal Audit")
        ra = m4_exp["randomization_audit"]
        itt = m4_exp["itt_tests"]
        col_a, col_b, col_c, col_d = st.columns(4)
        with col_a:
            render_kpi_card("SRM Split Check", f"{ra['free_delivery_share_pct']:.2f}% / {100-ra['free_delivery_share_pct']:.2f}%", f"Binomial p = {ra['srm_binom_p_value']:.4f}")
        with col_b:
            render_kpi_card("Night Ord / User Lift", f"+{itt['night_orders_per_user']['rel_lift_pct']:.2f}%", f"Welch p = {itt['night_orders_per_user']['p_value_welch']:.2e}")
        with col_c:
            render_kpi_card("Night Var CM / User", f"-₹{abs(itt['night_var_cm_per_user']['abs_diff']):,.2f}", f"p = {itt['night_var_cm_per_user']['p_value_welch']:.2e}")
        with col_d:
            render_kpi_card("Week 16 Lift (Decay)", f"{m4_exp['weekly_novelty'][-1]['pct_lift_orders_per_user']:+.2f}%", f"p = {m4_exp['weekly_novelty'][-1]['p_value_welch']:.4f} (Null)")

        st.dataframe(pd.DataFrame(m4_exp["weekly_novelty"]).round(4), width="stretch")

        st.markdown("---")
        st.subheader("Interactive CFO Policy & Unit Economics Simulator (8-Week Impact)")
        st.caption("Simulate operational changes anchored to observed cost_sheet.json economics (22% Net-GMV margin, ₹58 rider, ₹7 packaging, ₹2,300/store-night).")
        sim1, sim2, sim3 = st.columns(3)
        with sim1:
            sim_fee = st.slider("Night Delivery Fee (₹)", min_value=0, max_value=40, value=25, step=5)
        with sim2:
            sim_aov_lift = st.slider("Night AOV Uplift via Cart Minimums (%)", min_value=0, max_value=25, value=0, step=5)
        with sim3:
            sim_cities = st.multiselect(
                "Active Night Cities",
                options=all_cities,
                default=["Bengaluru", "Mumbai"],
                help="Baseline recommendation: Keep Bengaluru & Mumbai, pause Hyderabad & Gurugram.",
            )

        city_night_df = pd.DataFrame(m2_m3["city_night"])
        if sim_cities:
            sub_sim = city_night_df[city_night_df["city"].isin(sim_cities)].copy()
            post_night_cube = order_cube[order_cube["since_launch"] & order_cube["is_night"] & order_cube["city"].isin(sim_cities)]
            sim_orders = int(post_night_cube["orders"].sum())
            goods_margin = 0.22 * float((post_night_cube["net_gmv"] - post_night_cube["discounts"]).sum()) * (1.0 + sim_aov_lift / 100.0)
            sim_var_cm = goods_margin + sim_orders * (sim_fee - 58.0 - 7.0)
            sim_store_cost = float(sub_sim["store_costs"].sum())
            sim_full_cm = sim_var_cm - sim_store_cost
            sim_cm_per_order = sim_full_cm / sim_orders if sim_orders > 0 else 0.0
        else:
            sim_orders, sim_full_cm, sim_cm_per_order = 0, 0.0, 0.0

        status_quo_cm = float(pd.DataFrame(m2_m3["night_vs_day"]).set_index("day_night").loc["Night", "cm_total"])
        delta_vs_sq = sim_full_cm - status_quo_cm
        s1, s2, s3, s4 = st.columns(4)
        with s1:
            render_kpi_card("Simulated Night Orders", f"{sim_orders:,}", f"{len(sim_cities)} active city/cities (8 wks)")
        with s2:
            render_kpi_card("Simulated CM / Order", f"₹{sim_cm_per_order:,.2f}", f"Fee ₹{sim_fee} · AOV +{sim_aov_lift}%")
        with s3:
            render_kpi_card("Simulated 8-Week CM", f"₹{sim_full_cm:,.0f}", "Total net night contribution margin")
        with s4:
            render_kpi_card("Savings vs. Status Quo", f"₹{delta_vs_sq:+,.0f}", "vs. -₹714,893 baseline")

    with tab4:
        st.subheader("Official Definitions & Cost-Sheet Formulas")
        st.markdown(
            """
            - **Night Orders:** Orders placed between `00:00` and `03:59:59 IST` (`hour_ist IN {0, 1, 2, 3}`).
            - **Day Orders:** All other delivered orders (`06:00–23:59 IST`; hours `04–05` have `0` orders).
            - **Since Launch:** Orders placed on or after `2026-09-28 00:00:00 IST` (Weeks `9–16`, `56` calendar nights).
            - **Cleaning Waterfall:** `340,249` raw → `-3,702` duplicates → `-900` unique test rows (`917` raw) → `-8,661` cancelled → `-10,005` refund rows linked by `order_id` (`-R` stripped) = **`316,981` cleaned delivered orders**.
            - **Net Revenue (Net-GMV primary basis):** `0.22 × (Net GMV − Discount) + Delivery Fee` (`cost_sheet.json` gross margin `22%`, reconciled against Gross-GMV `-₹21.52` and Full Refund Write-Off `-₹34.44`).
            - **Fixed Night Store Cost:** `₹2,300/night` × `16` night-enabled stores × `56` nights = `896` store-nights (`₹2,060,800` total) anchored on `store_nights_calendar`.
            """
        )

        st.subheader("Download Executive Reports & Memos")
        dl1, dl2, dl3 = st.columns(3)
        cfo_pdf_path = PROJECT_ROOT / "reports" / "cfo_memo.pdf"
        final_pdf_path = PROJECT_ROOT / "reports" / "final_analysis.pdf"
        q12_md_path = PROJECT_ROOT / "reports" / "12_business_answers.md"
        with dl1:
            if cfo_pdf_path.exists():
                st.download_button(
                    "CFO Memo (PDF)",
                    data=cfo_pdf_path.read_bytes(),
                    file_name="zippto_cfo_memo.pdf",
                    mime="application/pdf",
                )
        with dl2:
            if final_pdf_path.exists():
                st.download_button(
                    "Full Report (PDF)",
                    data=final_pdf_path.read_bytes(),
                    file_name="zippto_final_analysis.pdf",
                    mime="application/pdf",
                )
        with dl3:
            if q12_md_path.exists():
                st.download_button(
                    "12 Answers (MD)",
                    data=q12_md_path.read_bytes(),
                    file_name="zippto_12_business_answers.md",
                    mime="text/markdown",
                )

        st.subheader("12 Business Questions — SQL Verification Reference")
        q = m2_m3["twelve_questions"]
        q4 = {r["day_night"]: r for r in q["Q04"]}
        q5 = {r["day_night"]: r for r in q["Q05"]}
        q6 = {r["day_night"]: r for r in q["Q06"]}
        q9 = {r["day_night"]: r for r in q["Q09"]}
        q_table = pd.DataFrame([
            {"Question": "Q1. Clean delivered orders (16 weeks)", "Verified Answer": f"{q['Q01'][0]['delivered_orders_clean']:,}"},
            {"Question": "Q2. Post-launch Net GMV rank", "Verified Answer": "1. Bengaluru ₹32.12M | 2. Mumbai ₹29.16M | 3. Gurugram ₹17.02M | 4. Hyderabad ₹16.82M"},
            {"Question": "Q3. Post-launch night order share", "Verified Answer": f"{q['Q03'][0]['night_order_share_pct']:.4f}% ({q['Q03'][0]['night_orders']:,} / {q['Q03'][0]['total_post_launch_orders']:,})"},
            {"Question": "Q4. AOV (GMV) since launch", "Verified Answer": f"Night ₹{q4['Night']['avg_gmv_inr']:.2f} | Day ₹{q4['Day']['avg_gmv_inr']:.2f}"},
            {"Question": "Q5. On-time delivery % since launch", "Verified Answer": f"Night {q5['Night']['on_time_pct']:.4f}% | Day {q5['Day']['on_time_pct']:.4f}%"},
            {"Question": "Q6. Contribution margin / order", "Verified Answer": f"Night ₹{q6['Night']['cm_per_order_inr']:.2f} | Day ₹{q6['Day']['cm_per_order_inr']:.2f}"},
            {"Question": "Q7. Worst city CM / night order", "Verified Answer": f"{q['Q07'][0]['city']} (₹{q['Q07'][0]['cm_per_night_order_inr']:.2f})"},
            {"Question": "Q8. Night repeat rate", "Verified Answer": f"{q['Q08'][0]['night_repeat_rate_pct']:.4f}% ({q['Q08'][0]['night_customers_2plus']:,} / {q['Q08'][0]['night_customers_1plus']:,})"},
            {"Question": "Q9. Refund rate (% of GMV)", "Verified Answer": f"Night {q9['Night']['refund_rate_pct']:.4f}% | Day {q9['Day']['refund_rate_pct']:.4f}%"},
            {"Question": "Q10. Duplicate rows removed", "Verified Answer": f"{q['Q10'][0]['duplicate_rows_removed']:,} ({q['Q10'][0]['non_test_duplicate_rows_removed']:,} non-test)"},
            {"Question": "Q11. Raw rows stamped in UTC", "Verified Answer": f"{q['Q11'][0]['raw_utc_rows']:,}"},
            {"Question": "Q12. Experiment night orders/user & lift", "Verified Answer": f"Free {q['Q12'][0]['free_delivery_orders_per_user']:.6f} vs Ctrl {q['Q12'][0]['control_orders_per_user']:.6f} (+{q['Q12'][0]['pct_lift']:.4f}%)"},
        ])
        st.table(q_table)

    with tab5:
        st.subheader("Bonus C — Ask the Data (Validated Read-Only SQL Interface)")
        presets = [t.sample_prompts[0] for t in QUERY_TEMPLATES.values()]
        chosen_preset = st.selectbox("Quick Sample Questions", options=presets)
        user_q = st.text_input("Or ask a natural-language question about Zippto Night Owl:", value=chosen_preset)
        if user_q.strip():
            ans = answer_question_safely(user_q)
            st.markdown(f"**Matched Analysis:** {ans['title']} — *{ans['description']}*")
            st.dataframe(ans["result_df"], width="stretch")
            with st.expander("View Validated Read-Only DuckDB SQL"):
                st.code(ans["sql"], language="sql")

        st.markdown("---")
        bonus = bundle.get("bonus", {})
        if bonus:
            b1, b2 = st.columns(2)
            with b1:
                st.subheader("Bonus A — Cross-Day Habit Analysis")
                hab = bonus["cross_day_habit"]
                m_hab = hab["matched_city_pre_stratum"]
                st.info(
                    f"Matched on city & pre-launch order volume (n={m_hab['matched_users_covered']:,} night adopters): "
                    f"Night adopters placed **{m_hab['matched_post_day_night_adopters']:.3f}** daytime orders vs. "
                    f"**{m_hab['matched_post_day_non_night']:.3f}** for matched non-night peers "
                    f"(diff = **{m_hab['matched_post_diff']:+.3f}**, p = {m_hab['matched_post_p_value']:.4f}). "
                    "Late-night ordering does **not** spill over into higher daytime frequency."
                )
                tier_df = pd.DataFrame(hab["tier_breakdown"]).rename(columns={
                    "night_tier": "Night Frequency Tier",
                    "users": "Users",
                    "pre_day_orders_mean": "Pre-Launch Day Orders",
                    "post_day_orders_mean": "Post-Launch Day Orders",
                    "day_orders_change": "Day Order Change",
                })
                st.plotly_chart(chart_habit_tiers(tier_df, dark_mode), width="stretch", theme=None)
                st.dataframe(
                    tier_df[["Night Frequency Tier", "Users", "Pre-Launch Day Orders", "Post-Launch Day Orders", "Day Order Change"]].round(3),
                    width="stretch",
                )

            with b2:
                st.subheader("Bonus B — 4-Week Night Demand Forecast (Weeks 17–20)")
                fc = bonus["night_demand_forecast"]
                hist_w = pd.DataFrame(fc["historical_weekly"])
                fut_w = pd.DataFrame(fc["weekly_forecast_w17_w20"])
                fig_fc = go.Figure()
                fig_fc.add_trace(go.Scatter(
                    x=hist_w["week_number"], y=hist_w["night_orders"],
                    mode="lines+markers", name="Actual Weekly Orders (W9–W16)", line=dict(width=2.5, color="#0284C7"),
                ))
                fig_fc.add_trace(go.Scatter(
                    x=fut_w["week_number"], y=fut_w["hw_damped_forecast_orders"],
                    mode="lines+markers", name="Damped Holt-Winters (W17–W20)",
                    line=dict(dash="dash", width=2.5, color="#F97316"),
                ))
                fig_fc.add_trace(go.Scatter(
                    x=list(fut_w["week_number"]) + list(fut_w["week_number"][::-1]),
                    y=list(fut_w["hw_ci95_high"]) + list(fut_w["hw_ci95_low"][::-1]),
                    fill="toself", fillcolor="rgba(249,115,22,0.18)",
                    line=dict(color="rgba(255,255,255,0)"), name="95% Prediction Interval",
                ))
                font_col = "#F3F4F6" if dark_mode else "#0F172A"
                fig_fc.update_layout(
                    template="plotly_dark" if dark_mode else "plotly_white",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#111827" if dark_mode else "#FFFFFF",
                    font=dict(color=font_col, size=11.5),
                    height=370,
                    margin=dict(l=48, r=24, t=40, b=68),
                    legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="center", x=0.5, font=dict(color=font_col)),
                    xaxis_title="Week Number",
                    yaxis_title="Weekly Night Orders",
                )
                fig_fc.update_xaxes(tickfont=dict(color=font_col), title_font=dict(color=font_col))
                fig_fc.update_yaxes(tickfont=dict(color=font_col), title_font=dict(color=font_col))
                st.plotly_chart(fig_fc, width="stretch", theme=None)
                st.dataframe(
                    fut_w[["week_number", "start_date", "end_date", "hw_damped_forecast_orders", "hw_ci80_low", "hw_ci80_high", "hw_ci95_low", "hw_ci95_high"]].round(1),
                    width="stretch",
                )


if __name__ == "__main__":
    main()
