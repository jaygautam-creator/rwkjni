import math

import pytest

from backend.app import config, metrics

from .helpers import pair, utc

TZ = config.LOCAL_TZ

# errors: +100, -200, +300, 0 ; actuals: 1000 each
PAIRS = [
    pair(utc(5, 0), 1100, 1000),
    pair(utc(5, 1), 800, 1000),
    pair(utc(6, 0), 1300, 1000),
    pair(utc(6, 1), 1000, 1000),
]


def test_percentile_linear_interpolation():
    assert metrics.percentile([4, 1, 3, 2], 50) == 2.5
    assert metrics.percentile([1, 2, 3, 4], 90) == pytest.approx(3.7)
    assert metrics.percentile([7], 95) == 7
    assert metrics.percentile([], 50) is None
    with pytest.raises(ValueError):
        metrics.percentile([1], 101)


def test_summary():
    result = metrics.summary(PAIRS)
    assert result["count"] == 4
    assert result["mae_mw"] == 150
    assert result["rmse_mw"] == pytest.approx(math.sqrt(35000))
    assert result["bias_mw"] == 50
    assert result["median_abs_error_mw"] == 150
    assert result["max_over_forecast_mw"] == 300
    assert result["max_under_forecast_mw"] == 200
    assert result["nmae_pct"] == pytest.approx(15)
    # sorted errors: -200, 0, 100, 300
    assert result["percentiles_mw"]["p50"] == 50
    assert result["percentiles_mw"]["p25"] == -50


def test_planning_buffer_uses_all_errors():
    result = metrics.planning_buffer(PAIRS)  # sorted errors: -200, 0, 100, 300
    assert result["p90_mw"] == pytest.approx(240)
    assert result["p95_mw"] == pytest.approx(270)
    assert result["coverage_pct"] == 75
    assert result["coverage_p95_pct"] == 75
    assert result["message"] == "Hold 240 MW of extra cover to be protected in 90% of hours."


def test_planning_buffer_is_clamped_at_zero():
    result = metrics.planning_buffer([pair(utc(5), 100, 400), pair(utc(5, 1), 100, 300)])
    assert (result["p90_mw"], result["p95_mw"], result["coverage_pct"]) == (0, 0, 100)


def test_by_forecast_level():
    pairs = [pair(utc(5), 2499, 2399), pair(utc(5), 2500, 2800), pair(utc(5), 4999, 4499)]
    low, high = metrics.by_forecast_level(pairs, 2500)
    assert (low["bucket_start_mw"], low["bucket_end_mw"], low["count"]) == (0, 2500, 1)
    assert (low["bias_mw"], low["mae_mw"]) == (100, 100)
    assert (high["bucket_start_mw"], high["count"]) == (2500, 2)
    assert (high["bias_mw"], high["mae_mw"]) == (100, 400)
    assert (high["p10_mw"], high["p90_mw"]) == pytest.approx((-220, 420))
    assert metrics.by_forecast_level([], 2500) == []


def test_by_hour_and_by_day():
    hours = metrics.by_hour(PAIRS, TZ)
    stats = [(h["hour"], h["mae_mw"], h["bias_mw"]) for h in hours]
    assert stats == [(0, 200, 200), (1, 100, -100)]
    assert hours[0]["p10_mw"] == pytest.approx(120)
    assert hours[0]["p90_mw"] == pytest.approx(280)
    days = metrics.by_day(PAIRS, TZ)
    assert [(d["mae_mw"], d["bias_mw"]) for d in days] == [(150, -50), (150, 150)]


def test_histogram_bins_are_contiguous():
    result = metrics.histogram(
        [pair(utc(5), 0, 1), pair(utc(5), 500, 0), pair(utc(5), 1200, 0)], 500
    )
    assert [(b["bin_start_mw"], b["count"]) for b in result] == [
        (-500, 1),
        (0, 0),
        (500, 1),
        (1000, 1),
    ]


def test_band_and_clipping():
    offsets = metrics.band_offsets(PAIRS, TZ)  # hour 0: P10=120, P90=280
    assert metrics.uncertainty_band(utc(9, 0), 1000, offsets, TZ) == pytest.approx((720, 880))
    assert metrics.uncertainty_band(utc(9, 0), 200, offsets, TZ) == pytest.approx((0, 80))
    assert metrics.uncertainty_band(utc(9, 5), 200, offsets, TZ) == (None, None)


def test_horizon_point_and_empty_input():
    assert metrics.horizon_point(6, PAIRS)["mae_mw"] == 150
    assert metrics.summary([])["mae_mw"] is None
    assert metrics.planning_buffer([])["message"] is None
    assert metrics.histogram([], 500) == []
