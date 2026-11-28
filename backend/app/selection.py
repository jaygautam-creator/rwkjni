"""Pure forecast-selection and alignment logic (SPEC 3.2 and 3.3). No I/O."""

from bisect import bisect_right
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo

from .elexon import Actual, Forecast


@dataclass(frozen=True, slots=True)
class Vintages:
    """All forecasts for one start_time, sorted by publish_time."""

    publish_times: list[datetime]
    forecasts: list[Forecast]


@dataclass(frozen=True, slots=True)
class Selected:
    """The forecast chosen for a target time."""

    start_time: datetime
    publish_time: datetime
    forecast_mw: float

    @property
    def lead_time_hours(self) -> float:
        """Hours between publication and the target time."""
        return (self.start_time - self.publish_time).total_seconds() / 3600


@dataclass(frozen=True, slots=True)
class Pair:
    """A selected forecast matched with the actual at the same start_time."""

    start_time: datetime
    publish_time: datetime
    forecast_mw: float
    actual_mw: float
    lead_time_hours: float

    @property
    def error_mw(self) -> float:
        """forecast - actual; positive means over-forecast (desk is short)."""
        return self.forecast_mw - self.actual_mw


Index = Mapping[datetime, Vintages]


def build_index(forecasts: Iterable[Forecast]) -> dict[datetime, Vintages]:
    """Group forecasts by start_time, each group sorted by publish_time."""
    groups: dict[datetime, list[Forecast]] = {}
    for row in forecasts:
        groups.setdefault(row.start_time, []).append(row)
    index = {}
    for start_time in sorted(groups):
        rows = sorted(groups[start_time], key=lambda r: r.publish_time)
        index[start_time] = Vintages([r.publish_time for r in rows], rows)
    return index


def decision_deadline(delivery_day: date, hour: int, tz: tzinfo) -> datetime:
    """The deadline on D-1 at `hour`:00 local time, returned in UTC."""
    local = datetime.combine(delivery_day - timedelta(days=1), time(hour), tzinfo=tz)
    return local.astimezone(UTC)


def latest_at_or_before(vintages: Vintages, cutoff: datetime) -> Forecast | None:
    """The forecast with the latest publish_time <= cutoff, or None."""
    position = bisect_right(vintages.publish_times, cutoff)
    return vintages.forecasts[position - 1] if position else None


def _select(
    index: Index,
    targets: Iterable[datetime],
    cutoff_for: Callable[[datetime], datetime],
) -> list[Selected]:
    selected = []
    for target in targets:
        row = latest_at_or_before(index[target], cutoff_for(target))
        if row is not None:
            selected.append(Selected(target, row.publish_time, row.generation))
    return selected


def targets_between(index: Index, first: date, last: date, tz: tzinfo) -> list[datetime]:
    """Sorted forecast start_times whose local date lies in [first, last]."""
    return sorted(t for t in index if first <= t.astimezone(tz).date() <= last)


def select_decision(
    index: Index, targets: Iterable[datetime], deadline_hour: int, tz: tzinfo
) -> list[Selected]:
    """Decision mode: latest publish at or before the D-1 deadline."""
    return _select(
        index,
        targets,
        lambda t: decision_deadline(t.astimezone(tz).date(), deadline_hour, tz),
    )


def select_horizon(
    index: Index, targets: Iterable[datetime], horizon_hours: float
) -> list[Selected]:
    """Horizon mode: latest publish at or before T - horizon."""
    offset = timedelta(hours=horizon_hours)
    return _select(index, targets, lambda t: t - offset)


def actuals_by_time(actuals: Iterable[Actual]) -> dict[datetime, float]:
    """Map start_time to actual MW."""
    return {a.start_time: a.generation for a in actuals}


def align(selected: Iterable[Selected], actuals: Mapping[datetime, float]) -> list[Pair]:
    """Match on exact start_time; targets with no actual are dropped."""
    return [
        Pair(s.start_time, s.publish_time, s.forecast_mw, actuals[s.start_time], s.lead_time_hours)
        for s in selected
        if s.start_time in actuals
    ]
