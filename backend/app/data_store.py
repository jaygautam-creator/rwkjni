"""Load the dataset according to DATA_SOURCE and cache it in-process."""

import json
import logging
import threading
from dataclasses import dataclass
from pathlib import Path

import httpx

from . import config, elexon

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Dataset:
    """Loaded data plus where it came from (`live` or `snapshot`)."""

    actuals: list[elexon.Actual]
    forecasts: list[elexon.Forecast]
    source: str


class DataUnavailableError(RuntimeError):
    """Raised when no data could be loaded."""


_cache: Dataset | None = None
_lock = threading.Lock()


def load_snapshot(path: Path = config.SNAPSHOT_PATH) -> Dataset:
    """Read and parse the committed snapshot JSON."""
    try:
        payload = json.loads(path.read_text())
        return Dataset(
            actuals=elexon.parse_actuals(payload["actuals"]),
            forecasts=elexon.parse_forecasts(payload["forecasts"]),
            source="snapshot",
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise DataUnavailableError(f"Could not read snapshot: {exc}") from exc


def load_live() -> Dataset:
    """Fetch from Elexon."""
    try:
        actuals, forecasts = elexon.fetch_all()
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise DataUnavailableError(f"Live fetch failed: {exc}") from exc
    return Dataset(actuals=actuals, forecasts=forecasts, source="live")


def _load(setting: str) -> Dataset:
    if setting == "snapshot":
        return load_snapshot()
    try:
        return load_live()
    except DataUnavailableError:
        if setting == "live":
            raise
        logger.warning("Live fetch failed; falling back to snapshot", exc_info=True)
        return load_snapshot()


def get_dataset() -> Dataset:
    """Return the cached dataset, loading it on first use."""
    global _cache
    with _lock:
        if _cache is None:
            _cache = _load(config.data_source_setting())
        return _cache
