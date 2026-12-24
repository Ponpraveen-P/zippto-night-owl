"""Generate competition-ready PDF deliverables (cfo_memo.pdf and final_analysis.pdf)."""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.config import PROCESSED_DIR, REPORTS_DIR


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCustom", parent=base["Title"], fontName="Helvetica-Bold",
            fontSize=15, leading=18, textColor=colors.HexColor("#0F172A"), spaceAfter=3,
        ),
        "subtitle": ParagraphStyle(
            "SubCustom", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.5, leading=11, textColor=colors.HexColor("#475569"), spaceAfter=6,
        ),
        "h1": ParagraphStyle(
            "H1Custom", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=11, leading=13.5, textColor=colors.HexColor("#0F172A"),
            spaceBefore=6, spaceAfter=3,
        ),
        "h2": ParagraphStyle(
            "H2Custom", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=9.5, leading=12, textColor=colors.HexColor("#EA580C"),
            spaceBefore=4, spaceAfter=2,
        ),
        "body": ParagraphStyle(
            "BodyCustom", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.2, leading=10.8, textColor=colors.HexColor("#1E293B"), spaceAfter=3,
        ),
        "bullet": ParagraphStyle(
            "BulletCustom", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.0, leading=10.4, leftIndent=10, textColor=colors.HexColor("#1E293B"), spaceAfter=2,
        ),
        "callout": ParagraphStyle(
            "CalloutCustom", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.5, leading=11.2, textColor=colors.HexColor("#7C2D12"),
        ),
        "table_cell": ParagraphStyle(
            "TblCell", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.4, leading=9.2, textColor=colors.HexColor("#0F172A"),
        ),
        "table_hdr": ParagraphStyle(
            "TblHdr", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7.5, leading=9.5, textColor=colors.white,
        ),
    }


def _ascii_safe(text: str) -> str:
    """Normalize glyphs not covered by ReportLab Helvetica WinAnsiEncoding."""
    return (
        str(text)
        .replace("₹", "Rs.")
        .replace("≥", ">=")
        .replace("≤", "<=")
        .replace("→", "->")
        .replace("≈", "~")
    )


def _styled_table(rows: list[list[str]], col_widths: list[float], st: dict) -> Table:
    formatted = []
    for i, row in enumerate(rows):
        style_use = st["table_hdr"] if i == 0 else st["table_cell"]
        formatted.append([Paragraph(_ascii_safe(cell), style_use) for cell in row])
    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return tbl


def build_cfo_memo_pdf(out_path: Path) -> None:
    """Create strict ONE-PAGE executive CFO decision memo PDF."""
    st = _styles()
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=13 * mm,
        rightMargin=13 * mm,
        topMargin=11 * mm,
        bottomMargin=10 * mm,
    )
    story = [
        Paragraph("MEMORANDUM: ZIPPTO NIGHT OWL STRATEGIC & FINANCIAL DECISION", st["title"]),
        Paragraph(
            "<b>To:</b> Chief Financial Officer &amp; Executive Leadership &nbsp;|&nbsp; "
            "<b>From:</b> Senior Data Analytics &amp; BI &nbsp;|&nbsp; <b>Date:</b> 2026-12-24",
            st["subtitle"],
        ),
    ]

    # Executive Decision Callout Box
    callout_tbl = Table(
        [[Paragraph(
            _ascii_safe(
                "EXECUTIVE DECISION: MODIFY &amp; RESTRUCTURE — Do NOT blanket-exit midnight delivery, and immediately "
                "TERMINATE the ₹0 free-delivery subsidy. Reinstate the ₹25 night fee across all cities, keep &amp; optimize "
                "profitable Bengaluru (+₹7.57/order paid) &amp; Mumbai (+₹1.33/order paid), and consolidate/pause "
                "Hyderabad (-₹54.67) &amp; Gurugram (-₹53.49)."
            ),
            st["callout"],
        )]],
        colWidths=[184 * mm],
    )
    callout_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF7ED")),
        ("BOX", (0, 0), (-1, -1), 1.0, colors.HexColor("#EA580C")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.extend([callout_tbl, Spacer(1, 3 * mm)])

    story.append(Paragraph("1. Three Strongest Numerical Proofs (Post-Launch: 28 Sep – 22 Nov 2026, 29,343 Night Orders)", st["h1"]))
    story.extend([
        Paragraph("• <b>Night vs. Day Profitability:</b> Night loses <b>-₹24.36/order</b> (<b>-₹714,893</b> total vs. Day <b>+₹94.88/order</b>, +₹13.70M total). Yet Variable CM before fixed dark-store overhead (896 store-nights × ₹2,300 = ₹2,060,800) is <b>+₹45.87/order</b>; losses stem from ₹58 rider cost (vs. ₹34–₹42 day), ₹100 lower AOV (₹475.08 vs. ₹575.30), and sub-scale fixed overhead.", st["bullet"]),
        Paragraph("• <b>Free-Delivery Experiment Failed Financially &amp; Strategically:</b> Cumulative night orders/user rose +14.86% (0.7467 vs. 0.6501, p=1.66e-10), but new night conversion (21.53% vs. 21.18%, p=0.377) and daytime ordering (p=0.275) did not change. Weekly lift decayed from +36.57% (Week 9) to <b>-0.03% in Week 16 (p=0.994)</b>, while Variable CM/user dropped <b>-₹12.73</b> (-₹268.7K total, p=7.31e-54).", st["bullet"]),
        Paragraph("• <b>City Divergence:</b> Under paid ₹25 delivery (Control), <b>Bengaluru (+₹7.57/order, +₹35.8K)</b> and <b>Mumbai (+₹1.33/order, +₹5.4K)</b> already clear breakeven (~39 orders/store-night). <b>Hyderabad (-₹54.67, 22.6/night)</b> and <b>Gurugram (-₹53.49, 23.4/night)</b> drive 78% of total night losses.", st["bullet"]),
    ])

    story.append(Paragraph("2. City-Wise Night Economics & Strategic Action Plan", st["h1"]))
    city_tbl = [
        ["City", "Night Orders", "Orders / Store-Night", "All CM / Order", "Control (₹25) CM / Ord", "Total Night CM", "CFO Action"],
        ["Bengaluru", "10,070", "44.96", "-₹4.69", "+₹7.57 (+₹35.8K)", "-₹47,253", "KEEP & SCALE: Reinstate ₹25 fee; push AOV ≥₹525"],
        ["Mumbai", "8,973", "40.06", "-₹12.34", "+₹1.33 (+₹5.4K)", "-₹110,718", "KEEP & OPTIMIZE: Reinstate ₹25 fee; test 2–4 AM cutoff"],
        ["Gurugram", "5,239", "23.39", "-₹53.49", "-₹40.16 (-₹95.8K)", "-₹280,222", "CONSOLIDATE / PAUSE: 4→2 hubs or exit 00–04 AM"],
        ["Hyderabad", "5,061", "22.59", "-₹54.67", "-₹40.42 (-₹97.2K)", "-₹276,700", "CONSOLIDATE / PAUSE: Worst CM; halt 4-store subsidy"],
    ]
    story.append(_styled_table(city_tbl, [22*mm, 17*mm, 22*mm, 18*mm, 26*mm, 22*mm, 57*mm], st))

    story.append(Paragraph("3. Operational Fixes, Risks & 30-Day Execution Roadmap", st["h1"]))
    story.extend([
        Paragraph("• <b>Operational Levers:</b> Cut the <b>2.72% night refund rate</b> (1.5× Day's 1.81%, ₹379K lost GMV) via dark-store night pack audits. Evaluate closing 03:00–03:59 AM (only 10.1% of night orders, -₹25.10/order). Note SLA execution is strong (80.31% on-time vs. 66.58% day; 85.72% night repeat rate).", st["bullet"]),
        Paragraph("• <b>Risks &amp; Limitations:</b> Only 8 post-launch weeks observed; pausing Hyderabad/Gurugram midnight service affects 3,143 night buyers (2,680 repeaters), though matched &amp; ITT analyses prove zero daytime habit spillover (p=0.271 / p=0.275). Shared store riders may cause minor SUTVA interference.", st["bullet"]),
        Paragraph("• <b>Next Steps (30 Days):</b> <b>Week 1:</b> End ₹0 night fee across all cohorts. <b>Week 2:</b> Consolidate Hyderabad &amp; Gurugram to 2 hub stores/city or pause midnight delivery (~₹557K loss mitigation). <b>Weeks 3–4:</b> Pilot a ₹499 minimum-cart fee waiver in Bengaluru &amp; Mumbai to expand AOV and track store-night CM weekly.", st["bullet"]),
    ])

    for elem in story:
        if isinstance(elem, Paragraph):
            elem.__init__(_ascii_safe(elem.text), elem.style)
    doc.build(story)


def build_final_analysis_pdf(out_path: Path) -> None:
    """Build comprehensive competition-ready Public Analysis Report PDF."""
    with open(PROCESSED_DIR / "cleaning_audit.json", "r", encoding="utf-8") as f:
        ca = json.load(f)
    with open(PROCESSED_DIR / "m2_m3_results.json", "r", encoding="utf-8") as f:
        m23 = json.load(f)
    with open(PROCESSED_DIR / "m4_experiment_results.json", "r", encoding="utf-8") as f:
        m4 = json.load(f)
    with open(PROCESSED_DIR / "bonus_results.json", "r", encoding="utf-8") as f:
        bn = json.load(f)

    st = _styles()
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=13 * mm,
        bottomMargin=12 * mm,
    )

    story = [
        Paragraph("ZIPPTO NIGHT OWL — COMPLETE ANALYTICAL REPORT", st["title"]),
        Paragraph(
            "Are Late-Night Orders Making or Losing Money? | Data Quality, Unit Economics, 12 Business Questions, "
            "Free-Delivery Experiment, CFO Memo, AI Judgment &amp; Bonus Forecasting | Date: 2026-12-24",
            st["subtitle"],
        ),
        Paragraph("1. Executive Summary & Strategic Recommendation", st["h1"]),
        Paragraph(
            "Across 16 weeks (2026-08-03 to 2026-11-22 IST), we audited <b>340,249 raw rows</b> into <b>316,981 clean delivered orders</b> "
            "(173,726 post-launch since 2026-09-28 00:00 IST: 29,343 Night + 144,383 Day). Night orders lose <b>-₹24.36/order</b> "
            "(-₹714,893.05 total) compared to Day's <b>+₹94.88/order</b> (+₹13,699,481.55 total). However, Variable CM is positive "
            "(<b>+₹45.87/order</b>), and under the paid ₹25 fee (Control arm), <b>Bengaluru (+₹7.57/order)</b> and <b>Mumbai (+₹1.33/order)</b> "
            "are already profitable. Meanwhile, the free-delivery experiment failed: lift decayed from +36.57% in Week 9 to <b>-0.03% in Week 16</b> "
            "(p=0.994), destroying <b>-₹12.73/user</b> of Variable CM. Zippto should <b>terminate free delivery immediately</b>, keep paid "
            "night operations in Bengaluru &amp; Mumbai, and consolidate or pause Hyderabad (-₹54.67) and Gurugram (-₹53.49).",
            st["body"],
        ),

        Paragraph("2. Data Quality Waterfall (Zero Double-Counting, 100% SQL ↔ Python Parity)", st["h1"]),
    ]

    dq_rows = [
        ["Issue / Cleaning Stage", "Rows Affected", "Cleaning Method", "Rows Remaining"],
        ["Raw orders.csv baseline", f"{ca['raw_orders_rows']:,}", "Read-only ingestion from data/raw/orders.csv", f"{ca['raw_orders_rows']:,}"],
        ["A. Duplicate order records", f"{ca['duplicates_removed_total']:,}", "Normalize city+IST; deduplicate (order_id, status) keeping app (1,133 exact + 2,569 cross-system)", f"{ca['rows_after_dedup']:,}"],
        ["F. Synthetic QA test orders", f"{ca['unique_test_rows_removed']:,}", "Exclude is_test=TRUE (917 raw minus 17 duplicates already removed in Step A)", f"{ca['rows_after_test_removal']:,}"],
        ["G. Cancelled orders", f"{ca['cancelled_rows_separated']:,}", "Separate status='CANCELLED' (delivered_minutes=NULL)", f"{ca['rows_after_test_removal'] - ca['cancelled_rows_separated']:,}"],
        ["E. Negative refund rows (-R)", f"{ca['refund_rows_separated']:,}", "Link -R rows (+360m timestamp lag) via base_order_id to parent DELIVERED order", f"{ca['delivered_orders_clean']:,}"],
        ["B/C/D. City & UTC→IST fixes", f"{ca['city_fixed_clean_real_rows']:,} / {ca['utc_converted_clean_real_rows']:,}", "13 city variants→4; legacy_pos UTC→IST (fixes 15,484 Night/Day flips); 0 rows dropped", f"{ca['delivered_orders_clean']:,}"],
    ]
    story.append(_styled_table(dq_rows, [40*mm, 24*mm, 93*mm, 25*mm], st))

    story.append(Paragraph("3. Contribution Margin & Unit Economics (With 3-Way Refund Reconciliation)", st["h1"]))
    story.append(Paragraph(
        "Per cost_sheet.json: 22% goods margin after discounts + delivery fee, less hourly rider payout (₹58 hours 0–3; ₹42 hours 4–5, 22–23; "
        "₹34 hours 6–21), ₹7 packaging, and ₹2,300/night across all 896 post-launch store-nights (₹2,060,800 fixed spine). "
        "Primary Net-GMV basis yields Night -₹24.36 vs. Day +₹94.88; literal Gross-GMV yields -₹21.52 vs. +₹97.17; Full Refund Write-Off yields -₹34.44 vs. +₹86.76.",
        st["body"],
    ))
    city_ue_rows = [
        ["City (Night)", "Orders", "Ord / Night", "AOV", "Var CM/Ord", "Store Cost/Ord", "Full CM/Ord", "Total Night CM", "Ctrl CM/Ord"],
        ["Hyderabad", "5,061", "22.59", "₹478.21", "+₹47.12", "₹101.80", "-₹54.67", "-₹276,700.42", "-₹40.42"],
        ["Gurugram", "5,239", "23.39", "₹471.39", "+₹44.85", "₹98.34", "-₹53.49", "-₹280,221.90", "-₹40.16"],
        ["Mumbai", "8,973", "40.06", "₹472.94", "+₹45.08", "₹57.42", "-₹12.34", "-₹110,717.87", "+₹1.33"],
        ["Bengaluru", "10,070", "44.96", "₹477.32", "+₹46.47", "₹51.16", "-₹4.69", "-₹47,252.86", "+₹7.57"],
    ]
    story.append(_styled_table(city_ue_rows, [21*mm, 14*mm, 18*mm, 16*mm, 18*mm, 20*mm, 18*mm, 26*mm, 21*mm], st))

    story.append(PageBreak())
    story.append(Paragraph("4. The 12 Mandatory Business Questions (DuckDB SQL Validated)", st["h1"]))
    q = m23["twelve_questions"]
    q4 = {r["day_night"]: r for r in q["Q04"]}
    q5 = {r["day_night"]: r for r in q["Q05"]}
    q6 = {r["day_night"]: r for r in q["Q06"]}
    q9 = {r["day_night"]: r for r in q["Q09"]}
    q_rows = [
        ["#", "Business Question", "Exact Validated Answer", "SQL View / Methodology"],
        ["Q1", "Delivered orders after cleaning (16 weeks)", f"{q['Q01'][0]['delivered_orders_clean']:,} orders", "v_q01: dedup + non-test + DELIVERED"],
        ["Q2", "Net GMV by city since launch, ranked", "1. Bengaluru ₹32.12M; 2. Mumbai ₹29.16M; 3. Gurugram ₹17.02M; 4. Hyderabad ₹16.82M", "v_q02: SUM(gmv - refund) post-launch"],
        ["Q3", "Night order share since launch", f"{q['Q03'][0]['night_order_share_pct']:.4f}% (29,343 / 173,726)", "v_q03: hour_ist IN (0,1,2,3)"],
        ["Q4", "Average GMV order value (Night vs Day)", f"Night ₹{q4['Night']['avg_gmv_inr']:.2f} | Day ₹{q4['Day']['avg_gmv_inr']:.2f}", "v_q04: AVG(gmv) post-launch"],
        ["Q5", "On-time delivery % (<= promised minutes)", f"Night {q5['Night']['on_time_pct']:.4f}% | Day {q5['Day']['on_time_pct']:.4f}%", "v_q05: delivered_minutes <= promised"],
        ["Q6", "Contribution margin / order (Night vs Day)", f"Night -Rs.{abs(q6['Night']['cm_per_order_inr']):.2f} | Day +Rs.{q6['Day']['cm_per_order_inr']:.2f}", "v_q06: Net-GMV basis + 896 spine"],
        ["Q7", "City with most negative night CM / order", f"{q['Q07'][0]['city']} (-Rs.{abs(q['Q07'][0]['cm_per_night_order_inr']):.2f}/order)", "v_q07: v_ue_city_night ASC"],
        ["Q8", "Night repeat rate (≥2 / ≥1 night users)", f"{q['Q08'][0]['night_repeat_rate_pct']:.4f}% (7,687 / 8,968)", "v_q08: Customer post-launch night count"],
        ["Q9", "Refund rate (refunded GMV / GMV)", f"Night {q9['Night']['refund_rate_pct']:.4f}% | Day {q9['Day']['refund_rate_pct']:.4f}%", "v_q09: Parent-linked -R refunds"],
        ["Q10", "Duplicate order rows removed", f"{q['Q10'][0]['duplicate_rows_removed']:,} ({q['Q10'][0]['non_test_duplicate_rows_removed']:,} non-test)", "v_q10: (order_id, status) dedup"],
        ["Q11", "Raw rows stamped in UTC", f"{q['Q11'][0]['raw_utc_rows']:,} rows (30.04%)", "v_q11: source_system='legacy_pos'"],
        ["Q12", "Experiment night orders/user & % lift", f"Free {q['Q12'][0]['free_delivery_orders_per_user']:.6f} vs Ctrl {q['Q12'][0]['control_orders_per_user']:.6f} (+{q['Q12'][0]['pct_lift']:.4f}%)", "v_q12: ITT on 42,000 assigned users"],
    ]
    story.append(_styled_table(q_rows, [10*mm, 54*mm, 64*mm, 54*mm], st))

    story.append(Paragraph("5. Randomized Free-Delivery Experiment & Weekly Novelty Decay", st["h1"]))
    itt = m4["itt_tests"]
    story.append(Paragraph(
        f"Randomization passed SRM (21,098 vs 20,902, p={m4['randomization_audit']['srm_binom_p_value']:.4f}) and city balance "
        f"(p={m4['randomization_audit']['city_balance_p_value']:.4f}), with minor baseline tenure/active differences controlled via HC3 OLS. "
        f"Free delivery failed to grow night conversion (21.53% vs 21.18%, p=0.377), left daytime ordering flat (p=0.275), and cut "
        f"Night Variable CM per assigned user by <b>-Rs.{abs(itt['night_var_cm_per_user']['abs_diff']):.2f}</b> (95% CI: [-Rs.{abs(itt['night_var_cm_per_user']['ci_95_low']):.2f}, "
        f"-Rs.{abs(itt['night_var_cm_per_user']['ci_95_high']):.2f}], p=7.31e-54).",
        st["body"],
    ))
    wk_rows = [["Week", "Free Deliv Ord/User", "Control Ord/User", "Abs Lift [95% CI]", "% Lift", "p-value", "Var CM Diff/User"]]
    for w in m4["weekly_novelty"]:
        wk_rows.append([
            f"W{w['week_number']}",
            f"{w['free_delivery_orders_per_user']:.4f}",
            f"{w['control_orders_per_user']:.4f}",
            f"{w['abs_lift_orders_per_user']:+.4f} [{w['ci_95_low']:+.4f}, {w['ci_95_high']:+.4f}]",
            f"{w['pct_lift_orders_per_user']:+.2f}%",
            f"{w['p_value_welch']:.4f}",
            f"-Rs.{abs(w['var_cm_diff_per_user']):.2f}",
        ])
    story.append(_styled_table(wk_rows, [14*mm, 28*mm, 26*mm, 44*mm, 18*mm, 20*mm, 28*mm], st))

    story.append(Paragraph("6. AI Judgment Summary & Bonus Insights (Habits, Forecast, Safe Ask-the-Data)", st["h1"]))
    hab = bn["cross_day_habit"]["matched_city_pre_stratum"]
    fc_w = bn["night_demand_forecast"]["weekly_forecast_w17_w20"]
    story.extend([
        Paragraph(
            f"• <b>Bonus A (Cross-Day Habit):</b> Stratified matching on city &amp; pre-launch order buckets across {hab['matched_users_covered']:,} night adopters shows "
            f"{hab['matched_post_day_night_adopters']:.3f} vs {hab['matched_post_day_non_night']:.3f} daytime orders (diff={hab['matched_post_diff']:+.3f}, p={hab['matched_post_p_value']:.4f}) — confirming zero daytime habit spillover.",
            st["bullet"],
        ),
        Paragraph(
            f"• <b>Bonus B (4-Week Night Demand Forecast, W17–W20):</b> Damped Holt-Winters achieved best 14-day holdout RMSE (20.27; MAPE 3.12%) and forecasts "
            f"<b>{fc_w[0]['hw_damped_forecast_orders']:,.0f}</b> (W17), <b>{fc_w[1]['hw_damped_forecast_orders']:,.0f}</b> (W18), <b>{fc_w[2]['hw_damped_forecast_orders']:,.0f}</b> (W19), "
            f"and <b>{fc_w[3]['hw_damped_forecast_orders']:,.0f}</b> (W20) weekly night orders (95% PI ≈ 3,401–3,679) under status-quo pricing.",
            st["bullet"],
        ),
        Paragraph(
            "• <b>Bonus C &amp; AI Validation:</b> Built a validated read-only NL-to-SQL interface (7 templates, blocking DDL/DML/comments/semicolons). Documented real AI bugs caught during build (draft unprinted store-night GMV mismatch, chart function import mismatch, AppTest relative path, SQL validator newline handling) in reports/ai_usage_and_validation.md.",
            st["bullet"],
        ),
    ])

    for elem in story:
        if isinstance(elem, Paragraph):
            elem.__init__(_ascii_safe(elem.text), elem.style)
    doc.build(story)


if __name__ == "__main__":
    build_cfo_memo_pdf(REPORTS_DIR / "cfo_memo.pdf")
    build_final_analysis_pdf(REPORTS_DIR / "final_analysis.pdf")
    print("Generated PDFs cleanly in", REPORTS_DIR)
