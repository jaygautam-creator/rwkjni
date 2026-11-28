from datetime import date, timedelta

from backend.app import config, selection

from .helpers import actual, forecast, utc

TZ = config.LOCAL_TZ
MINUTE = timedelta(minutes=1)


def _decision(published):
    target = utc(10, 18)
    index = selection.build_index([forecast(target, p, mw) for p, mw in published])
    return selection.select_decision(index, [target], 11, TZ)


def test_deadline_is_11_uk_time_on_previous_day():
    assert selection.decision_deadline(date(2026, 1, 10), 11, TZ) == utc(9, 11)
    # British Summer Time: 11:00 local is 10:00 UTC.
    assert selection.decision_deadline(date(2026, 7, 10), 11, TZ) == utc(9, 10, month=7)


def test_publish_exactly_at_deadline_is_included():
    selected = _decision([(utc(9, 9, 30), 1.0), (utc(9, 11), 2.0)])
    assert selected[0].forecast_mw == 2.0
    assert selected[0].lead_time_hours == 31.0


def test_publish_one_minute_after_deadline_is_excluded():
    selected = _decision([(utc(9, 9, 30), 1.0), (utc(9, 11) + MINUTE, 2.0)])
    assert selected[0].forecast_mw == 1.0


def test_target_without_qualifying_forecast_is_skipped():
    assert _decision([(utc(9, 11) + MINUTE, 2.0)]) == []


def test_horizon_boundary():
    target = utc(10, 12)
    cutoff = target - timedelta(hours=4)
    index = selection.build_index(
        [
            forecast(target, cutoff + MINUTE, 3.0),
            forecast(target, cutoff, 2.0),
            forecast(target, cutoff - timedelta(hours=2), 1.0),
        ]
    )
    [chosen] = selection.select_horizon(index, [target], 4)
    assert (chosen.forecast_mw, chosen.lead_time_hours) == (2.0, 4.0)
    assert selection.select_horizon(index, [target], 7) == []


def test_missing_actuals_are_dropped_and_half_hours_ignored():
    selected = [
        selection.Selected(utc(10, 1), utc(9, 9), 100.0),
        selection.Selected(utc(10, 2), utc(9, 9), 200.0),
    ]
    actuals = selection.actuals_by_time([actual(utc(10, 1), 90.0), actual(utc(10, 2, 30), 999.0)])
    [only] = selection.align(selected, actuals)
    assert (only.start_time, only.error_mw) == (utc(10, 1), 10.0)


def test_targets_between_uses_local_dates():
    index = selection.build_index([forecast(utc(day, 23), utc(1), 1.0) for day in (1, 2, 3)])
    assert selection.targets_between(index, date(2026, 1, 2), date(2026, 1, 2), TZ) == [utc(2, 23)]
