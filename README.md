# ZIPPTO NIGHT OWL — Are Late-Night Orders Making or Losing Money?

**Data Analyst (Gen AI) Build Challenge — End-to-End Analytics, SQL, Causal Experimentation & BI Architecture**

> **Live Dashboard:** *Pending Streamlit Community Cloud deployment (will be added once deployed and verified in incognito without login).*  
> **GitHub Repository:** https://github.com/Ponpraveen-P/zippto-night-owl

---

## Executive Summary & Key Findings

Zippto operates 10-minute grocery delivery across four cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`). Eight weeks ago (`2026-09-28 00:00 IST`), Zippto launched midnight–4 AM delivery (`00:00–03:59 IST`) across `16` night-enabled dark stores and randomly waived the `₹25` night delivery fee for half of its `42,000` customers.

After auditing and cleaning **`340,249` raw records** into **`316,981` cleaned delivered orders** (`173,726` post-launch: `29,343` Night + `144,383` Day):

1. **Night Operations Currently Lose Money (-₹24.36/order; -₹714,893.05 total vs. Day +₹94.88/order):** Night orders generate positive variable margin (**+₹45.87/order**) before store overhead, but `₹2,060,800` of fixed store-night costs (`896 store-nights × ₹2,300`), higher rider costs (`₹58` vs. `₹34–₹42`), and lower AOV (`₹475.08` vs. `₹575.30`) turn total Contribution Margin negative.
2. **Paid-Delivery Bengaluru & Mumbai Are Already Profitable — Losses Stem from the Free-Delivery Waiver & Half-Scale Cities:** Under the `control` `₹25` delivery fee, **Bengaluru (`+₹7.57/order`)** and **Mumbai (`+₹1.33/order`)** are positive. **Hyderabad (`-₹54.67/order`, `22.59` orders/store-night)** and **Gurugram (`-₹53.49/order`, `23.39` orders/store-night)** drive `78%` of night losses.
3. **Free Delivery Destroyed Profit & Its Lift Vanished by Week 16:** Cumulative night orders/user rose `+14.86%` (`0.7467` vs. `0.6501`, `p = 1.66e-10`), yet conversion (`21.53%` vs. `21.18%`, `p = 0.377`) and daytime ordering (`p = 0.275`) did not move, weekly lift decayed from `+36.57%` (Week 9) to **`-0.03%` (Week 16, `p = 0.994`)**, and Variable CM per assigned user dropped **-₹12.73** (`p = 7.31e-54`).
4. **CFO Recommendation:** **MODIFY & RESTRUCTURE** — Immediately terminate the ₹0 delivery subsidy, keep and scale paid night delivery in Bengaluru & Mumbai, and consolidate or pause midnight service in Hyderabad & Gurugram.

---

## Project Architecture

```text
zippto-night-owl/
├── data/
│   ├── raw/                  # Untouched source files (CSVs gitignored; docs/cost_sheet tracked)
│   ├── cleaned/              # Local intermediate cleaned CSVs (gitignored)
│   ├── processed/            # Local DuckDB & analysis outputs (audit/results JSONs)
│   └── dashboard/            # Compact 1.56 MB anonymous Parquet/JSON cubes for Streamlit
├── sql/
│   ├── 01_data_cleaning.sql
│   ├── 02_contribution_margin.sql
│   └── 03_twelve_business_questions.sql
├── src/
│   ├── config.py
│   ├── clean_data.py         # M1 cleaning pipeline + DuckDB/Pandas parity checks
│   ├── unit_economics.py     # M2 cost-sheet margin + M3 12 SQL questions executor
│   ├── experiment_analysis.py# M4 randomization audit, ITT, HC3 OLS, weekly novelty
│   ├── build_dashboard_data.py
│   ├── bonus_analyses.py     # Bonus A (Cross-Day Habit) & Bonus B (4-Week Forecast)
│   ├── ask_the_data.py       # Bonus C (Safe read-only NL-to-SQL template engine)
│   └── generate_pdfs.py      # Generates cfo_memo.pdf (1 page) & final_analysis.pdf
├── notebooks/
│   ├── 01_data_quality.ipynb
│   ├── 02_unit_economics.ipynb
│   └── 03_experiment_analysis.ipynb
├── dashboard/
│   ├── app.py                # Streamlit + Plotly dashboard (8 KPIs, 6 filters, 12+ charts)
│   └── components/
│       ├── metrics.py
│       └── charts.py
├── reports/
│   ├── dataset_inventory.md
│   ├── data_dictionary.md
│   ├── data_quality_report.md
│   ├── unit_economics_report.md
│   ├── 12_business_answers.md
│   ├── experiment_analysis.md
│   ├── cfo_memo.md & cfo_memo.pdf
│   ├── ai_usage_and_validation.md
│   ├── bonus_analyses.md
│   ├── walkthrough_qa_and_description.md
│   ├── final_analysis.pdf
│   ├── daily_progress_log.md
│   └── competition_compliance_checklist.md
├── tests/                    # Automated pytest suite (cleaning, economics, SQL, dashboard, bonuses)
├── requirements.txt
└── .gitignore
```

---

## Installation & Reproduction Steps

### 1. Environment Setup
```powershell
git clone https://github.com/Ponpraveen-P/zippto-night-owl.git
cd zippto-night-owl
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Run the Dashboard Immediately (Using Included `data/dashboard/` Cubes)
```powershell
streamlit run dashboard/app.py
```

### 3. Full Pipeline Reproduction from Raw Dataset
Place the official competition dataset files (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`) inside `data/raw/`, then run:
```powershell
python -m src.clean_data
python -m src.unit_economics
python -m src.experiment_analysis
python -m src.bonus_analyses
python -m src.build_dashboard_data
python -m src.generate_pdfs
pytest -v
```

---

## Technologies Used

- **Data & SQL Engine:** Python 3.13, DuckDB 2.0, Pandas 3.1, PyArrow, NumPy
- **Statistics & Forecasting:** SciPy, Statsmodels (`HC3` OLS, Damped Holt-Winters Exponential Smoothing)
- **Visualization & BI:** Streamlit, Plotly, Matplotlib
- **Reporting & Testing:** ReportLab, Jupyter (`nbformat` / `nbclient`), Pytest
