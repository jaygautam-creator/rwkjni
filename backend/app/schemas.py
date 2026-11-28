"""Pydantic response models."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Mode = Literal["decision", "horizon"]


class Health(BaseModel):
    status: str
    data_source: str
    actual_rows: int
    forecast_rows: int


class Meta(BaseModel):
    delivery_start: date
    delivery_end: date
    timezone: str
    decision_deadline_hour_local: int
    decision_deadline_rule: str
    publish_times: list[datetime]
    publish_times_of_day_utc: list[str]
    available_horizons: list[int]
    max_horizon_hours: int


class SeriesPoint(BaseModel):
    """Band fields are omitted from the JSON outside decision mode."""

    start_time: datetime
    actual_mw: float
    forecast_mw: float
    publish_time: datetime
    lead_time_hours: float
    band_low_mw: float | None = None
    band_high_mw: float | None = None


class ForecastPoint(BaseModel):
    start_time: datetime
    forecast_mw: float


class DecisionPoint(ForecastPoint):
    publish_time: datetime
    lead_time_hours: float
    band_low_mw: float | None
    band_high_mw: float | None


class ActualPoint(BaseModel):
    start_time: datetime
    actual_mw: float


class Vintage(BaseModel):
    publish_time: datetime
    points: list[ForecastPoint]


class DaySummary(BaseModel):
    forecast_energy_mwh: float | None
    actual_energy_mwh: float | None
    mae_mw: float | None
    bias_mw: float | None
    forecast_hours: int
    actual_periods: int
    compared_hours: int


class CorrectedPoint(BaseModel):
    start_time: datetime
    corrected_mw: float


class CorrectedDay(BaseModel):
    model: Literal["linear"]
    buffer_p90_mw: float
    buffer_p95_mw: float
    energy_mwh: float
    mae_mw: float
    bias_mw: float
    points: list[CorrectedPoint]


class Day(BaseModel):
    delivery_date: date
    decision_deadline: datetime
    decision_forecast: list[DecisionPoint]
    actuals: list[ActualPoint]
    vintages: list[Vintage]
    summary: DaySummary
    corrected: CorrectedDay | None = None


class Summary(BaseModel):
    count: int
    mae_mw: float | None
    rmse_mw: float | None
    bias_mw: float | None
    median_abs_error_mw: float | None
    max_over_forecast_mw: float | None
    max_under_forecast_mw: float | None
    nmae_pct: float | None
    percentiles_mw: dict[str, float | None]


class PlanningBuffer(BaseModel):
    p90_mw: float | None
    p95_mw: float | None
    coverage_pct: float | None
    coverage_p95_pct: float | None
    message: str | None


class HourStats(BaseModel):
    hour: int
    count: int
    mae_mw: float
    bias_mw: float
    p10_mw: float
    p90_mw: float


class ForecastLevelStats(BaseModel):
    bucket_start_mw: int
    bucket_end_mw: int
    count: int
    bias_mw: float
    mae_mw: float
    p10_mw: float
    p90_mw: float


class HistogramBin(BaseModel):
    bin_start_mw: int
    bin_end_mw: int
    count: int


class DayStats(BaseModel):
    delivery_date: date
    count: int
    mae_mw: float
    bias_mw: float


class Accuracy(BaseModel):
    mode: Mode
    horizon_hours: int | None
    summary: Summary
    planning_buffer: PlanningBuffer
    by_hour: list[HourStats]
    histogram: list[HistogramBin]
    by_day: list[DayStats]
    by_forecast_level: list[ForecastLevelStats]


class HorizonPoint(BaseModel):
    horizon_hours: int
    count: int
    mae_mw: float | None
    rmse_mw: float | None
    bias_mw: float | None


class ModelSummary(BaseModel):
    model: Literal["raw", "constant", "linear"]
    count: int
    mae_mw: float | None
    rmse_mw: float | None
    bias_mw: float | None
    nmae_pct: float | None
    buffer_p90_mw: float | None
    buffer_p95_mw: float | None
    coverage_p90_pct: float | None
    coverage_p95_pct: float | None


class CorrectionSummary(BaseModel):
    test_start: date | None
    test_end: date | None
    test_days: int
    test_hours: int
    min_train_days: int
    models: list[ModelSummary]
    mae_improvement_pct: float | None
    rmse_improvement_pct: float | None


class CorrectionHour(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    start_time: datetime
    delivery_date: date
    forecast_mw: float
    corrected_mw: float
    actual_mw: float
    buffer_p90_mw: float
    buffer_p95_mw: float


class CorrectionParams(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    delivery_date: date
    a: float
    b: float
    train_days: int
    train_hours: int


class CorrectionDay(BaseModel):
    delivery_date: date
    count: int
    raw_mae_mw: float
    linear_mae_mw: float
