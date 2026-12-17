"""Central configuration for the AI-Based Smart Healthcare Prediction and Analysis System.

Database credentials are read from environment variables or from the local
``.env`` file (which is excluded from version control, see NFR-SEC-04).
"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
MODELS_DIR = BASE_DIR / "models"
ALL_MODELS_DIR = MODELS_DIR / "all_models"
REPORTS_DIR = BASE_DIR / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"
LOG_DIR = BASE_DIR / "logs"
ASSETS_DIR = BASE_DIR / "assets"


def _load_env_file(path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file into os.environ (without overriding)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Database (XAMPP MariaDB / MySQL)
# ---------------------------------------------------------------------------
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "healthcare_app"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "smart_healthcare"),
}
# Optional: XAMPP on macOS also exposes a unix socket. Leave empty to use TCP.
DB_UNIX_SOCKET = os.getenv("DB_UNIX_SOCKET", "")

# ---------------------------------------------------------------------------
# Application settings
# ---------------------------------------------------------------------------
APP_NAME = "AI Smart Healthcare"
APP_FULL_NAME = "AI-Based Smart Healthcare Prediction & Analysis System"
APP_VERSION = "1.0.0"
TIMEZONE = "Asia/Dhaka"

USER_SESSION_TIMEOUT_MIN = 30      # FR-AUTH-11
ADMIN_SESSION_TIMEOUT_MIN = 15     # FR-AUTH-11
MAX_FAILED_LOGINS = 5              # FR-AUTH-10
LOCKOUT_MINUTES = 5                # FR-AUTH-10
HISTORY_PAGE_SIZE = 10             # FR-HIS-05
ADMIN_PAGE_SIZE = 15

DISEASES = {
    "diabetes": {
        "label": "Diabetes",
        "icon": ":material/water_drop:",
        "positive": "The model indicates a higher likelihood of diabetes",
        "negative": "The model indicates a lower likelihood of diabetes",
        "color": "#0E7C86",
    },
    "heart": {
        "label": "Heart Disease",
        "icon": ":material/cardiology:",
        "positive": "The model indicates a higher likelihood of heart disease",
        "negative": "The model indicates a lower likelihood of heart disease",
        "color": "#D1495B",
    },
    "parkinson": {
        "label": "Parkinson's Disease",
        "icon": ":material/neurology:",
        "positive": "The model indicates a higher likelihood of Parkinson's disease",
        "negative": "The model indicates a lower likelihood of Parkinson's disease",
        "color": "#5B4DB7",
    },
}

DISCLAIMER = (
    "This result is an educational estimate produced by a machine-learning model trained on a "
    "public dataset. It is not a medical diagnosis. Please consult a qualified healthcare "
    "professional about any medical concern."
)
SHORT_DISCLAIMER = (
    "Academic prototype for learning and demonstration only. Not a clinically validated "
    "diagnostic tool. Do not use it to make medical decisions."
)
