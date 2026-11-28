import pytest

from backend.app import data_store, elexon

from .helpers import utc


def row(start, published, mw, **extra):
    return {"startTime": start, "publishTime": published, "generation": mw, **extra}


def test_actuals_dedupe_keeps_latest_publish_and_filters_fuel_and_range():
    start = "2026-01-05T01:00:00Z"
    parsed = elexon.parse_actuals(
        [
            row(start, "2026-01-05T03:00:00Z", 2, fuelType="WIND"),
            row(start, "2026-01-05T02:00:00Z", 1, fuelType="WIND"),
            row(start, "2026-01-05T09:00:00Z", 9, fuelType="GAS"),
            row("2026-01-01T23:30:00Z", "2026-01-02T01:00:00Z", 5, fuelType="WIND"),
        ]
    )
    assert [(a.start_time, a.generation) for a in parsed] == [(utc(5, 1), 2.0)]
    assert parsed[0].start_time.utcoffset() is not None


def test_forecast_dedupe_on_publish_and_start():
    parsed = elexon.parse_forecasts(
        [
            row("2026-01-05T01:00:00Z", "2026-01-04T09:30:00Z", 1),
            row("2026-01-05T01:00:00Z", "2026-01-04T09:30:00Z", 2),
            row("2026-01-05T01:00:00Z", "2026-01-04T11:30:00Z", 3),
        ]
    )
    assert [f.generation for f in parsed] == [2.0, 3.0]


def _fail():
    raise ValueError("boom")


def test_auto_falls_back_to_snapshot(monkeypatch):
    monkeypatch.setattr(elexon, "fetch_all", _fail)
    assert data_store._load("auto").source == "snapshot"


def test_live_mode_does_not_fall_back(monkeypatch):
    monkeypatch.setattr(elexon, "fetch_all", _fail)
    with pytest.raises(data_store.DataUnavailableError):
        data_store._load("live")
