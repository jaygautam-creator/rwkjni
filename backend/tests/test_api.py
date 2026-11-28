import pytest

from backend.app import config


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["data_source"] == "snapshot"
    assert body["actual_rows"] > 0 and body["forecast_rows"] > 0


def test_meta(client):
    body = client.get("/api/meta").json()
    assert body["delivery_start"] == "2026-01-02"
    assert body["delivery_end"] == "2026-02-01"
    assert body["available_horizons"] == list(config.HORIZONS)
    assert body["publish_times"]


def test_series_band_only_in_decision_mode(client):
    params = {"start": "2026-01-10", "end": "2026-01-10"}
    decision = client.get("/api/series", params=params).json()
    assert len(decision) == 24
    assert decision[0]["band_low_mw"] <= decision[0]["band_high_mw"]
    horizon = client.get(
        "/api/series", params={**params, "mode": "horizon", "horizon_hours": 4}
    ).json()
    assert "band_low_mw" not in horizon[0]
    assert all(p["lead_time_hours"] >= 4 for p in horizon)


def test_day(client):
    body = client.get("/api/day", params={"delivery_date": "2026-01-15"}).json()
    assert len(body["decision_forecast"]) == 24
    assert len(body["actuals"]) == 48
    assert body["vintages"] and body["vintages"][0]["points"]
    assert body["decision_deadline"] == "2026-01-14T11:00:00Z"
    assert all(p["publish_time"] <= body["decision_deadline"] for p in body["decision_forecast"])
    assert body["summary"]["actual_energy_mwh"] == pytest.approx(
        sum(a["actual_mw"] for a in body["actuals"]) / 2
    )


def test_accuracy_both_modes(client):
    decision = client.get("/api/accuracy").json()
    assert decision["summary"]["count"] == sum(b["count"] for b in decision["histogram"])
    assert len(decision["by_hour"]) == 24
    assert len(decision["by_day"]) == 31
    assert decision["planning_buffer"]["p95_mw"] >= decision["planning_buffer"]["p90_mw"]
    levels = decision["by_forecast_level"]
    assert sum(b["count"] for b in levels) == decision["summary"]["count"]
    assert 89 <= decision["planning_buffer"]["coverage_pct"] <= 91
    horizon = client.get("/api/accuracy", params={"mode": "horizon", "horizon_hours": 0})
    assert horizon.status_code == 200
    assert horizon.json()["horizon_hours"] == 0


def test_horizon_curve(client):
    body = client.get("/api/horizon-curve").json()
    assert [p["horizon_hours"] for p in body] == list(config.HORIZONS)
    counts = {p["horizon_hours"]: p["count"] for p in body}
    assert all(counts[h] == 744 for h in config.HORIZONS if h <= 42)
    # WINDFOR publishes end at 21:00 UTC two days ahead, so some hours never have a 48 h forecast.
    assert counts[48] == 589


@pytest.mark.parametrize(
    "url",
    [
        "/api/series?mode=bad",
        "/api/accuracy?mode=bad",
        "/api/accuracy?mode=horizon",
        "/api/accuracy?mode=horizon&horizon_hours=-1",
        "/api/accuracy?mode=horizon&horizon_hours=73",
        "/api/series?mode=horizon&horizon_hours=100",
        "/api/series?start=2026-01-01",
        "/api/series?end=2026-02-02",
        "/api/series?start=2026-01-10&end=2026-01-09",
        "/api/day",
        "/api/day?delivery_date=nope",
        "/api/day?delivery_date=2026-03-01",
    ],
)
def test_validation_422(client, url):
    assert client.get(url).status_code == 422


def test_horizon_limit_is_inclusive(client):
    assert client.get("/api/accuracy?mode=horizon&horizon_hours=72").status_code == 200


def test_cors(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
