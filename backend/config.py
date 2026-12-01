"""Configurable thresholds and LLM settings for RootFix."""
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Google Gemini configuration (never hard-coded)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_TIMEOUT_SECONDS = 20.0
GEMINI_MAX_RETRIES = 1

# Alert detection thresholds (Feature 4)
ALERT_RECENT_DAYS = 14
ALERT_PREV_DAYS = 28
ALERT_SURGE_MULTIPLIER = 3.0       # e.g., 3x rise in recent 14 days vs prior 14-day baseline
ALERT_MIN_RECENT_COUNT = 5         # minimum complaints in recent window to trigger surge alert
ALERT_REPEAT_MIN_COUNT = 8         # minimum reopened/repeat complaints of same category+block
ALERT_REPEAT_RATE_PCT = 35.0       # repeat rate threshold (%) to trigger repeat-reopen alert

# Officer feedback ranking thresholds (Feature 6)
FEEDBACK_MIN_DECISIONS = 5         # minimum decisions before down-ranking a recommendation type
FEEDBACK_LOW_ACCEPTANCE_PCT = 30.0 # below 30% acceptance -> ranked lower + labeled "Often rejected by officers"

# CSV upload limits (Feature 1)
CSV_MAX_BYTES = 5 * 1024 * 1024    # 5 MB
CSV_REQUIRED_COLUMNS = [
    "text",
    "department",
    "district",
    "block",
    "category",
    "created_date",
    "status",
    "reopened",
    "resolution_note",
]
