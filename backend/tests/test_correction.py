from dataclasses import replace
from datetime import date, timedelta

import pytest

from backend.app import correction, data_store
from backend.app.analysis import Analysis

from .helpers import pair, utc

FIRST = utc(1, 0)


def synthetic(days: int = 16, skip: tuple[int, ...] = ()):
    """Three hours a day with a noisy linear forecast-to-actual relation."""
    return [
        pair(
            FIRST + timedelta(days=d, hours=h),
            5000 + 700 * h + 100 * d,
            1000 + 0.7 * (5000 + 700 * h + 100 * d) + 37 * ((d * 7 + h) % 5),
        )
        for d in range(days)
        if d not in skip
        for h in range(3)
    ]


def day_of(index: int) -> date:
    return date(2026, 1, 1) + timedelta(days=index)


def snapshot_of(result: correction.WalkForward, day: date):
    """Everything the model said about `day` before its outcome was known."""
    said = [
        (h.start_time, h.corrected_mw, h.buffer_p90_mw, h.buffer_p95_mw)
        for h in result.hours
        if h.delivery_date == day
    ]
    return said, [p for p in result.params if p.delivery_date == day]


@pytest.mark.parametrize("model", ["constant", "linear"])
def test_no_leakage_day_d_actuals_only_affect_d_plus_2_onwards(model):
    target = 11
    clean = synthetic()
    poisoned = [
        replace(p, actual_mw=p.actual_mw * 20 + 90_000)
        if p.start_time.date() == day_of(target)
        else p
        for p in clean
    ]
    before = correction.walk_forward(clean, model)
    after = correction.walk_forward(poisoned, model)
    for index in range(target + 2):  # everything up to and including D+1
        assert snapshot_of(after, day_of(index)) == snapshot_of(before, day_of(index))
    # and the test has teeth: D+2 does learn from D
    assert snapshot_of(after, day_of(target + 2)) != snapshot_of(before, day_of(target + 2))


def test_training_window_is_calendar_based_and_needs_seven_days():
    result = correction.walk_forward(synthetic(), "linear")
    first = result.params[0]
    # days 1-7 are the first seven training days, so the first test day is day 9 (7 + 2)
    assert (first.delivery_date, first.train_days, first.train_hours) == (day_of(8), 7, 21)
    # a missing D-2 must not let the window slide forward onto D-1
    gappy = correction.walk_forward(synthetic(skip=(10,)), "linear")
    by_date = {p.delivery_date: p for p in gappy.params}
    assert by_date[day_of(12)].train_days == 10  # days with index <= 10, one of them missing


def test_ols_hand_computed():
    # x mean 2, y mean 4; sxy = 4, sxx = 2 -> b = 2, a = 0
    assert correction.ols_fit([1, 2, 3], [2, 4, 6]) == pytest.approx((0, 2))
    assert correction.ols_fit([0, 1, 2, 3], [1, 3, 2, 4]) == pytest.approx((1.3, 0.8))


def test_ols_zero_variance_and_bad_input():
    assert correction.ols_fit([5, 5, 5], [1, 2, 6]) == (3, 0.0)
    with pytest.raises(ValueError):
        correction.ols_fit([], [])
    with pytest.raises(ValueError):
        correction.ols_fit([1], [1, 2])


def test_predictions_are_clipped_at_zero():
    train = [pair(FIRST + timedelta(days=d), 1000 + d, 2 * d) for d in range(7)]
    low = pair(FIRST + timedelta(days=8), 0, 50)  # the line predicts below zero at x=0
    result = correction.walk_forward([*train, low], "linear")
    assert [h.corrected_mw for h in result.hours] == [0.0]


def test_constant_model_and_buffers():
    train = [pair(FIRST + timedelta(days=d), 1000 + 100 * d, 900) for d in range(7)]
    test = pair(FIRST + timedelta(days=8), 2000, 900)
    [hour] = correction.walk_forward([*train, test], "constant").hours
    assert hour.corrected_mw == pytest.approx(2000 - 400)  # mean training error is 400
    assert hour.buffer_p90_mw == pytest.approx(240)  # P90 of -300..300 in steps of 100
    [raw] = correction.walk_forward([*train, test], "raw").hours
    assert (raw.corrected_mw, raw.buffer_p90_mw) == (2000, pytest.approx(640))


@pytest.fixture(scope="module")
def analysis():
    return Analysis(data_store.load_snapshot())


def test_first_test_day(analysis):
    # SPEC 8.2: at least 7 training days, all <= D-2. With delivery days starting 2 Jan the
    # seventh is 8 Jan, so the first test day is 10 Jan. (The "9 Jan" in 8.2/8.5 contradicts
    # this rule and the 552 hours of 8.5.)
    for result in analysis.correction.values():
        assert result.params[0].delivery_date == date(2026, 1, 10)
        assert result.params[0].train_days == 7
        assert min(h.delivery_date for h in result.hours) == date(2026, 1, 10)


def test_models_are_compared_on_identical_hours(analysis):
    hours = {
        m: [(h.start_time, h.actual_mw) for h in r.hours] for m, r in analysis.correction.items()
    }
    assert hours["raw"] == hours["constant"] == hours["linear"]
    assert len(hours["raw"]) == 552


@pytest.mark.parametrize(
    ("model", "mae", "bias", "rmse", "coverage"),
    [
        ("raw", 2103, 1856, 2630, 85.1),
        ("constant", 1501, 303, 1962, None),
        ("linear", 1266, 264, 1685, 89.3),
    ],
)
def test_reference_numbers_from_spec_8_5(analysis, model, mae, bias, rmse, coverage):
    row = next(m for m in analysis.correction_summary["models"] if m["model"] == model)
    assert analysis.correction_summary["test_hours"] == 552
    assert row["mae_mw"] == pytest.approx(mae, rel=0.01)
    assert row["bias_mw"] == pytest.approx(bias, rel=0.01)
    assert row["rmse_mw"] == pytest.approx(rmse, rel=0.01)
    if coverage is not None:
        assert row["coverage_p90_pct"] == pytest.approx(coverage, abs=1.5)


def test_api_correction_endpoints(client):
    summary = client.get("/api/correction/summary")
    assert summary.status_code == 200
    assert [m["model"] for m in summary.json()["models"]] == ["raw", "constant", "linear"]
    assert summary.json()["test_start"] == "2026-01-10"
    for url in ("/api/correction/series", "/api/correction/series?model=constant"):
        response = client.get(url)
        assert response.status_code == 200 and len(response.json()) == 552
    params = client.get("/api/correction/params").json()
    assert len(params) == 23 and set(params[0]) >= {"a", "b", "train_days", "train_hours"}
    by_day = client.get("/api/correction/by-day").json()
    assert len(by_day) == 23 and sum(d["count"] for d in by_day) == 552


@pytest.mark.parametrize("model", ["raw", "quadratic", ""])
def test_api_correction_series_422(client, model):
    assert client.get(f"/api/correction/series?model={model}").status_code == 422


def test_api_day_corrected_block(client):
    before = client.get("/api/day?delivery_date=2026-01-09").json()
    assert before["corrected"] is None
    body = client.get("/api/day?delivery_date=2026-01-15").json()
    block = body["corrected"]
    assert len(block["points"]) == 24 and block["buffer_p95_mw"] >= block["buffer_p90_mw"]
    assert block["energy_mwh"] == pytest.approx(sum(p["corrected_mw"] for p in block["points"]))
    assert body["summary"]["mae_mw"] == pytest.approx(1093.625)  # existing fields unchanged
