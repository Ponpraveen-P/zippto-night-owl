"""Central configuration and business definitions for Zippto Night Owl."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CLEANED_DIR = DATA_DIR / "cleaned"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = PROJECT_ROOT / "reports"
SQL_DIR = PROJECT_ROOT / "sql"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"
TESTS_DIR = PROJECT_ROOT / "tests"
DUCKDB_PATH = PROCESSED_DIR / "zippto.duckdb"

# Canonical city mapping covering all 13 raw variants (case + trailing spaces + aliases)
CITY_MAP: dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES: tuple[str, ...] = ("Bengaluru", "Mumbai", "Gurugram", "Hyderabad")

# Official time boundaries in IST (Asia/Kolkata, UTC+05:30)
IST_TZ = "Asia/Kolkata"
WEEK1_START_IST = "2026-08-03 00:00:00"
LAUNCH_START_IST = "2026-09-28 00:00:00"
STUDY_END_IST = "2026-11-23 00:00:00"  # Exclusive upper bound (16 weeks: Aug 3 - Nov 22)
NIGHT_HOURS: tuple[int, ...] = (0, 1, 2, 3)  # 00:00 to 03:59:59 IST
