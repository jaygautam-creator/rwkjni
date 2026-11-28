"""Constants from docs/SPEC.md and environment-driven settings."""

import os
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_URL = "https://data.elexon.co.uk/bmrs/api/v1"
HTTP_TIMEOUT_SECONDS = 60.0
FUEL_TYPE = "WIND"

WINDFOR_PUBLISH_FROM = datetime(2025, 12, 28, 0, 0, tzinfo=UTC)
WINDFOR_PUBLISH_TO = datetime(2026, 2, 2, 0, 0, tzinfo=UTC)
FUELHH_PUBLISH_FROM = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
FUELHH_PUBLISH_TO = datetime(2026, 2, 2, 12, 0, tzinfo=UTC)

# Delivery days D (UK local), i.e. decision days D-1 in January 2026.
DELIVERY_START = date(2026, 1, 2)
DELIVERY_END = date(2026, 2, 1)

TIMEZONE = "Europe/London"
LOCAL_TZ = ZoneInfo(TIMEZONE)
DECISION_DEADLINE_HOUR_LOCAL = 11

HORIZONS = (0, 1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 30, 36, 42, 48)
MAX_HORIZON_HOURS = 72
HISTOGRAM_BIN_MW = 500
FORECAST_LEVEL_BUCKET_MW = 2500

# Bias correction (SPEC 8): train on delivery days <= D - TRAIN_LAG_DAYS.
TRAIN_LAG_DAYS = 2
MIN_TRAIN_DAYS = 7
ERROR_PERCENTILES = (5, 10, 25, 50, 75, 90, 95)

SNAPSHOT_PATH = Path(__file__).resolve().parent.parent / "data" / "snapshot.json"
DEFAULT_STATIC_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
CORS_ORIGINS = ["http://localhost:5173"]
DATA_SOURCES = ("auto", "live", "snapshot")


def static_dir() -> Path:
    """Directory of the built frontend: the STATIC_DIR env var, default frontend/dist."""
    return Path(os.getenv("STATIC_DIR") or DEFAULT_STATIC_DIR)


def data_source_setting() -> str:
    """Return the DATA_SOURCE env var; defaults to `snapshot` on Vercel, else `auto`."""
    default = "snapshot" if os.getenv("VERCEL") else "auto"
    value = os.getenv("DATA_SOURCE", default).strip().lower()
    if value not in DATA_SOURCES:
        raise ValueError(f"DATA_SOURCE must be one of {DATA_SOURCES}, got {value!r}")
    return value
