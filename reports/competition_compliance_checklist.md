# Zippto Night Owl — Competition Compliance Checklist

**Audit Date:** 2026-12-24  
**Conservative Deadline:** 2026-12-26 23:59:00 IST (~2 days, 3 hours remaining)  
**Policy:** Incomplete external deployment/submission items remain unchecked `[ ]` until actually executed and verified live.

---

| Status | Requirement | Verification / Status Notes |
|---|---|---|
| [x] | Individual project | Built independently inside isolated `zippto-night-owl` workspace; zero shared/copied team code. |
| [x] | Original implementation | Custom DuckDB SQL, Python pipeline, Streamlit/Plotly dashboard, PDFs, and tests authored specifically for Zippto v1.1. |
| [x] | Official dataset used | Verified untouched raw files in `data/raw/` (`340,249` raw rows, `cost_sheet.json`, `questions.md`). |
| [x] | AI usage transparently documented | Completed in `reports/ai_usage_and_validation.md`, including genuine observed mistakes and fixes. |
| [x] | Raw data preserved | Read-only preservation enforced in `src/clean_data.py` and verified by `test_raw_files_preserved_and_unmodified`. |
| [x] | All cleaning decisions documented | Waterfall & A–J audit in `reports/data_quality_report.md`, `notebooks/01_data_quality.ipynb`, and `sql/01_data_cleaning.sql`. |
| [x] | All 12 business questions answered | Documented in `reports/12_business_answers.md` with exact SQL views `v_q01`–`v_q12`. |
| [x] | Every answer has an executable query | Executed and verified against DuckDB + Pandas in `tests/test_unit_economics_and_questions.py`. |
| [x] | Contribution margin validated | Full `896` store-night calendar spine, `cost_sheet.json` reconciliation, and 3-way refund sensitivity tested. |
| [x] | Experiment analysis validated | SRM, city/pre-launch A/A balance, ITT tests, HC3 OLS sensitivity, and weekly novelty decay verified in `tests/test_experiment_and_dashboard.py`. |
| [x] | Dashboard metrics match report | Verified via automated `pytest` assertions + `AppTest` + local `HTTP 200` server check. |
| [ ] | **Dashboard public link tested (incognito, no login)** | **Pending:** Requires user approval to deploy to Streamlit Community Cloud and test the live public URL in an incognito browser before Dec 26 23:59 IST. |
| [ ] | **Report public link tested** | **Pending:** `reports/final_analysis.pdf` and `reports/cfo_memo.pdf` are generated and tracked in the repo, and should be verified publicly (GitHub raw/blob or uploaded public Drive/Notion PDF link) at submission time. |
| [x] | GitHub repository public | Public repository live at `https://github.com/Ponpraveen-P/zippto-night-owl` *(needs final `git push` on user approval for latest commits)*. |
| [x] | Genuine incremental commit history | Incremental local commits spanning Dec 21–24 (`998edc9` through today's verified commits) with real timestamps. |
| [x] | Three-line project description prepared | Included in `reports/walkthrough_qa_and_description.md`. |
| [x] | AI walkthrough questions prepared | 25 tailored beginner-friendly Q&As in `reports/walkthrough_qa_and_description.md`. |
| [x] | No secrets or credentials exposed | `.gitignore` excludes `.env`, secrets, `.venv/`, raw CSVs, and `.duckdb`; verified via `git ls-files`. |
| [ ] | **Final submission links verified** | **Pending:** Complete final push (`git push`), live Streamlit Community Cloud deploy, incognito URL test, and portal submission form check before Dec 26 23:59 IST. |
