"""Elexon BMRS client: fetch, parse and deduplicate FUELHH and WINDFOR rows."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from . import config


@dataclass(frozen=True, slots=True)
class Actual:
    """Half-hourly actual wind generation."""

    start_time: datetime
    publish_time: datetime
    generation: float


@dataclass(frozen=True, slots=True)
class Forecast:
    """One hourly forecast point from one WINDFOR publish."""

    start_time: datetime
    publish_time: datetime
    generation: float


def parse_utc(value: str) -> datetime:
    """Parse an ISO-8601 timestamp into an aware UTC datetime (naive input is assumed UTC)."""
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_utc(value: datetime) -> str:
    """Format an aware datetime as `YYYY-MM-DDTHH:MM:SSZ`."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _record(cls: type, row: dict[str, Any]):
    return cls(
        start_time=parse_utc(row["startTime"]),
        publish_time=parse_utc(row["publishTime"]),
        generation=float(row["generation"]),
    )


def dedupe_actuals(actuals: Iterable[Actual]) -> list[Actual]:
    """Keep the latest-published row per start_time; result is sorted by start_time."""
    latest: dict[datetime, Actual] = {}
    for row in actuals:
        current = latest.get(row.start_time)
        if current is None or row.publish_time >= current.publish_time:
            latest[row.start_time] = row
    return [latest[key] for key in sorted(latest)]


def dedupe_forecasts(forecasts: Iterable[Forecast]) -> list[Forecast]:
    """Keep one row per (publish_time, start_time); the last one seen wins."""
    unique = {(row.publish_time, row.start_time): row for row in forecasts}
    return [unique[key] for key in sorted(unique)]


def in_delivery_range(start_time: datetime) -> bool:
    """True if the UK-local date of start_time is within the delivery days."""
    day = start_time.astimezone(config.LOCAL_TZ).date()
    return config.DELIVERY_START <= day <= config.DELIVERY_END


def parse_actuals(rows: Iterable[dict[str, Any]]) -> list[Actual]:
    """Parse FUELHH rows: WIND only, delivery days only, deduplicated.

    Rows without a `fuelType` field (our snapshot) are taken to be WIND.
    """
    wind = (r for r in rows if r.get("fuelType", config.FUEL_TYPE) == config.FUEL_TYPE)
    parsed = (_record(Actual, r) for r in wind)
    return dedupe_actuals(a for a in parsed if in_delivery_range(a.start_time))


def parse_forecasts(rows: Iterable[dict[str, Any]]) -> list[Forecast]:
    """Parse WINDFOR rows and deduplicate them."""
    return dedupe_forecasts(_record(Forecast, r) for r in rows)


def _get_stream(client: httpx.Client, dataset: str, params: dict[str, str]) -> list[dict]:
    response = client.get(f"{config.BASE_URL}/datasets/{dataset}/stream", params=params)
    response.raise_for_status()
    return response.json()


def _window(start: datetime, end: datetime) -> dict[str, str]:
    return {"publishDateTimeFrom": format_utc(start), "publishDateTimeTo": format_utc(end)}


def fetch_all() -> tuple[list[Actual], list[Forecast]]:
    """Fetch actuals and forecasts for the spec windows.

    Raises `httpx.HTTPError` on network/HTTP failure and `ValueError` on empty data.
    """
    with httpx.Client(timeout=config.HTTP_TIMEOUT_SECONDS) as client:
        fuel_params = _window(config.FUELHH_PUBLISH_FROM, config.FUELHH_PUBLISH_TO)
        actual_rows = _get_stream(client, "FUELHH", {**fuel_params, "fuelType": config.FUEL_TYPE})
        forecast_rows = _get_stream(
            client, "WINDFOR", _window(config.WINDFOR_PUBLISH_FROM, config.WINDFOR_PUBLISH_TO)
        )
    actuals, forecasts = parse_actuals(actual_rows), parse_forecasts(forecast_rows)
    if not actuals or not forecasts:
        raise ValueError("Elexon returned no usable rows")
    return actuals, forecasts
