from datetime import UTC, datetime

from backend.app.elexon import Actual, Forecast
from backend.app.selection import Pair


def utc(day: int, hour: int = 0, minute: int = 0, month: int = 1) -> datetime:
    return datetime(2026, month, day, hour, minute, tzinfo=UTC)


def forecast(start: datetime, published: datetime, mw: float) -> Forecast:
    return Forecast(start, published, mw)


def actual(start: datetime, mw: float, published: datetime | None = None) -> Actual:
    return Actual(start, published or start, mw)


def pair(start: datetime, forecast_mw: float, actual_mw: float) -> Pair:
    return Pair(start, start, forecast_mw, actual_mw, 0.0)
