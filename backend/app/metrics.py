"""Pure error metrics (SPEC 3.4 and 3.5). No I/O. Error = forecast - actual, in MW."""

import math
from collections.abc import Iterable, Sequence
from datetime import datetime, tzinfo

from .config import ERROR_PERCENTILES
from .selection import Pair


def percentile(values: Sequence[float], q: float) -> float | None:
    """The q-th percentile (0-100) with linear interpolation, like numpy's default.

    With sorted data x[0..n-1], the rank is r = (n - 1) * q / 100 and the result is
    x[floor(r)] + (r - floor(r)) * (x[floor(r) + 1] - x[floor(r)]).
    Returns None for empty input.
    """
    if not 0 <= q <= 100:
        raise ValueError("q must be between 0 and 100")
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * q / 100
    lower = math.floor(rank)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (rank - lower) * (ordered[upper] - ordered[lower])


def _mean(values: Sequence[float]) -> float | None:
    return math.fsum(values) / len(values) if values else None


def mae(errors: Sequence[float]) -> float | None:
    """Mean absolute error."""
    return _mean([abs(e) for e in errors])


def rmse(errors: Sequence[float]) -> float | None:
    """Root mean squared error."""
    mean_square = _mean([e * e for e in errors])
    return None if mean_square is None else math.sqrt(mean_square)


def bias(errors: Sequence[float]) -> float | None:
    """Mean signed error."""
    return _mean(errors)


def summary(pairs: Sequence[Pair]) -> dict:
    """Headline metrics.

    max_over_forecast_mw and max_under_forecast_mw are non-negative magnitudes
    (0 if there is no error in that direction). Fields are None when there is no data.
    """
    errors = [p.error_mw for p in pairs]
    mean_actual = _mean([p.actual_mw for p in pairs])
    mean_abs = mae(errors)
    return {
        "count": len(errors),
        "mae_mw": mean_abs,
        "rmse_mw": rmse(errors),
        "bias_mw": bias(errors),
        "median_abs_error_mw": percentile([abs(e) for e in errors], 50),
        "max_over_forecast_mw": max(0.0, max(errors)) if errors else None,
        "max_under_forecast_mw": max(0.0, -min(errors)) if errors else None,
        "nmae_pct": mean_abs / mean_actual * 100 if mean_actual else None,
        "percentiles_mw": {f"p{q}": percentile(errors, q) for q in ERROR_PERCENTILES},
    }


def _coverage_pct(errors: Sequence[float], buffer_mw: float) -> float:
    return sum(e <= buffer_mw for e in errors) / len(errors) * 100


def planning_buffer(pairs: Sequence[Pair]) -> dict:
    """P90 and P95 of all errors, clamped at >= 0, with their empirical coverage.

    coverage_pct (and coverage_p95_pct) is the share of hours with error <= buffer.
    """
    errors = [p.error_mw for p in pairs]
    if not errors:
        keys = ("p90_mw", "p95_mw", "coverage_pct", "coverage_p95_pct", "message")
        return dict.fromkeys(keys)
    p90 = max(0.0, percentile(errors, 90))
    p95 = max(0.0, percentile(errors, 95))
    return {
        "p90_mw": p90,
        "p95_mw": p95,
        "coverage_pct": _coverage_pct(errors, p90),
        "coverage_p95_pct": _coverage_pct(errors, p95),
        "message": f"Hold {p90:,.0f} MW of extra cover to be protected in 90% of hours.",
    }


def errors_by_hour(pairs: Iterable[Pair], tz: tzinfo) -> dict[int, list[float]]:
    """Group errors by local hour of day."""
    groups: dict[int, list[float]] = {}
    for p in pairs:
        groups.setdefault(p.start_time.astimezone(tz).hour, []).append(p.error_mw)
    return groups


def by_hour(pairs: Sequence[Pair], tz: tzinfo) -> list[dict]:
    """MAE, bias and P10/P90 error for each local hour that has data."""
    return [
        {
            "hour": hour,
            "count": len(errors),
            "mae_mw": mae(errors),
            "bias_mw": bias(errors),
            "p10_mw": percentile(errors, 10),
            "p90_mw": percentile(errors, 90),
        }
        for hour, errors in sorted(errors_by_hour(pairs, tz).items())
    ]


def by_forecast_level(pairs: Sequence[Pair], bucket_mw: int) -> list[dict]:
    """Error stats per forecast bucket [k*bucket, (k+1)*bucket); empty buckets are omitted."""
    groups: dict[int, list[float]] = {}
    for p in pairs:
        groups.setdefault(math.floor(p.forecast_mw / bucket_mw), []).append(p.error_mw)
    return [
        {
            "bucket_start_mw": k * bucket_mw,
            "bucket_end_mw": (k + 1) * bucket_mw,
            "count": len(errors),
            "bias_mw": bias(errors),
            "mae_mw": mae(errors),
            "p10_mw": percentile(errors, 10),
            "p90_mw": percentile(errors, 90),
        }
        for k, errors in sorted(groups.items())
    ]


def histogram(pairs: Sequence[Pair], bin_mw: int) -> list[dict]:
    """Counts in fixed bins [k*bin, (k+1)*bin), including empty bins between min and max."""
    counts: dict[int, int] = {}
    for p in pairs:
        key = math.floor(p.error_mw / bin_mw)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return []
    return [
        {"bin_start_mw": k * bin_mw, "bin_end_mw": (k + 1) * bin_mw, "count": counts.get(k, 0)}
        for k in range(min(counts), max(counts) + 1)
    ]


def by_day(pairs: Sequence[Pair], tz: tzinfo) -> list[dict]:
    """MAE and bias per local delivery day."""
    groups: dict = {}
    for p in pairs:
        groups.setdefault(p.start_time.astimezone(tz).date(), []).append(p.error_mw)
    return [
        {"delivery_date": day, "count": len(e), "mae_mw": mae(e), "bias_mw": bias(e)}
        for day, e in sorted(groups.items())
    ]


def horizon_point(horizon_hours: int, pairs: Sequence[Pair]) -> dict:
    """One entry of the horizon curve."""
    errors = [p.error_mw for p in pairs]
    return {
        "horizon_hours": horizon_hours,
        "count": len(errors),
        "mae_mw": mae(errors),
        "rmse_mw": rmse(errors),
        "bias_mw": bias(errors),
    }


def band_offsets(pairs: Sequence[Pair], tz: tzinfo) -> dict[int, tuple[float, float]]:
    """Per local hour, the (P10, P90) of the error."""
    return {
        hour: (percentile(errors, 10), percentile(errors, 90))
        for hour, errors in errors_by_hour(pairs, tz).items()
    }


def uncertainty_band(
    start_time: datetime,
    forecast_mw: float,
    offsets: dict[int, tuple[float, float]],
    tz: tzinfo,
) -> tuple[float | None, float | None]:
    """(low, high) = (forecast - P90, forecast - P10), clipped at 0.

    Returns (None, None) if that hour of day has no error history.
    """
    hour_offsets = offsets.get(start_time.astimezone(tz).hour)
    if hour_offsets is None:
        return None, None
    p10, p90 = hour_offsets
    return max(0.0, forecast_mw - p90), max(0.0, forecast_mw - p10)


def correction_summary(hours: Sequence) -> dict:
    """Out-of-sample metrics for walk-forward results (objects like correction.CorrectedHour).

    Buffers are the mean over days of each day's buffer; coverage is the share of hours
    whose error was within that day's own buffer.
    """
    errors = [h.error_mw for h in hours]
    mean_abs = mae(errors)
    mean_actual = _mean([h.actual_mw for h in hours])
    daily = {h.delivery_date: h for h in hours}.values()

    def coverage(attribute: str) -> float | None:
        within = [h.error_mw <= getattr(h, attribute) for h in hours]
        return sum(within) / len(within) * 100 if within else None

    return {
        "count": len(errors),
        "mae_mw": mean_abs,
        "rmse_mw": rmse(errors),
        "bias_mw": bias(errors),
        "nmae_pct": mean_abs / mean_actual * 100 if mean_actual else None,
        "buffer_p90_mw": _mean([h.buffer_p90_mw for h in daily]),
        "buffer_p95_mw": _mean([h.buffer_p95_mw for h in daily]),
        "coverage_p90_pct": coverage("buffer_p90_mw"),
        "coverage_p95_pct": coverage("buffer_p95_mw"),
    }
