"""Walk-forward bias correction (SPEC section 8). Pure: no I/O.

No peeking: the model for delivery day D is trained only on delivery days <= D-2, because the
actuals for D-1 are still incomplete at the decision deadline (11:00 on D-1).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from typing import Literal

from . import config
from .metrics import percentile
from .selection import Pair

Model = Literal["raw", "constant", "linear"]
MODELS: tuple[Model, ...] = ("raw", "constant", "linear")


@dataclass(frozen=True, slots=True)
class CorrectedHour:
    """One out-of-sample prediction and the buffer that was known when it was made."""

    start_time: datetime
    delivery_date: date
    forecast_mw: float
    corrected_mw: float
    actual_mw: float
    buffer_p90_mw: float
    buffer_p95_mw: float

    @property
    def error_mw(self) -> float:
        """corrected - actual; positive means the desk is short."""
        return self.corrected_mw - self.actual_mw


@dataclass(frozen=True, slots=True)
class DayParams:
    """Model fitted for one delivery day: prediction = max(0, a + b * forecast)."""

    delivery_date: date
    a: float
    b: float
    train_days: int
    train_hours: int


@dataclass(frozen=True)
class WalkForward:
    """All test-range predictions and per-day parameters of one model."""

    hours: list[CorrectedHour]
    params: list[DayParams]


def ols_fit(xs: Sequence[float], ys: Sequence[float]) -> tuple[float, float]:
    """Least-squares (a, b) for y = a + b*x.

    If x has no variance the slope is undefined; returns (mean(y), 0).
    """
    if not xs or len(xs) != len(ys):
        raise ValueError("xs and ys must be non-empty and the same length")
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    variance = sum((x - mean_x) ** 2 for x in xs)
    if variance == 0:
        return mean_y, 0.0
    b = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / variance
    return mean_y - b * mean_x, b


def _fit(model: Model, train: Sequence[Pair]) -> tuple[float, float]:
    if model == "raw":
        return 0.0, 1.0
    if model == "constant":
        return -sum(p.error_mw for p in train) / len(train), 1.0
    if model == "linear":
        return ols_fit([p.forecast_mw for p in train], [p.actual_mw for p in train])
    raise ValueError(f"unknown model {model!r}")


def _predict(a: float, b: float, forecast_mw: float) -> float:
    return max(0.0, a + b * forecast_mw)


def walk_forward(
    pairs: Sequence[Pair],
    model: Model,
    min_train_days: int = config.MIN_TRAIN_DAYS,
    tz: tzinfo = config.LOCAL_TZ,
) -> WalkForward:
    """Refit for every delivery day on an expanding window of days <= D-2.

    Days with fewer than `min_train_days` training days produce no results. Buffers are the
    P90/P95 of the fitted model's training errors, clamped at >= 0 (SPEC 8.4).
    """
    by_day: dict[date, list[Pair]] = {}
    for pair in sorted(pairs, key=lambda p: p.start_time):
        by_day.setdefault(pair.start_time.astimezone(tz).date(), []).append(pair)

    hours: list[CorrectedHour] = []
    params: list[DayParams] = []
    for day in sorted(by_day):
        cutoff = day - timedelta(days=config.TRAIN_LAG_DAYS)
        train_days = [d for d in by_day if d <= cutoff]
        if len(train_days) < max(1, min_train_days):
            continue
        train = [p for d in train_days for p in by_day[d]]
        a, b = _fit(model, train)
        errors = [_predict(a, b, p.forecast_mw) - p.actual_mw for p in train]
        buffers = [max(0.0, percentile(errors, q)) for q in (90, 95)]
        params.append(DayParams(day, a, b, len(train_days), len(train)))
        hours.extend(
            CorrectedHour(
                p.start_time,
                day,
                p.forecast_mw,
                _predict(a, b, p.forecast_mw),
                p.actual_mw,
                *buffers,
            )
            for p in by_day[day]
        )
    return WalkForward(hours, params)
