"""FastAPI application exposing the WindSight API under /api."""

import threading
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import config, data_store, schemas
from .analysis import Analysis

router = APIRouter(prefix="/api")
_analysis: Analysis | None = None
_lock = threading.Lock()


def get_analysis() -> Analysis:
    """Build the analysis on first request and reuse it afterwards."""
    global _analysis
    with _lock:
        if _analysis is None:
            _analysis = Analysis(data_store.get_dataset())
        return _analysis


AnalysisDep = Annotated[Analysis, Depends(get_analysis)]
HorizonParam = Annotated[int | None, Query(ge=0, le=config.MAX_HORIZON_HOURS)]


def _require_horizon(mode: str, horizon_hours: int | None) -> None:
    if mode == "horizon" and horizon_hours is None:
        raise HTTPException(422, "horizon_hours is required when mode=horizon")


def _check_date(value: date) -> None:
    if not config.DELIVERY_START <= value <= config.DELIVERY_END:
        raise HTTPException(
            422, f"date must be between {config.DELIVERY_START} and {config.DELIVERY_END}"
        )


@router.get("/health", response_model=schemas.Health)
def health(analysis: AnalysisDep):
    """Service status and row counts."""
    dataset = analysis.dataset
    return {
        "status": "ok",
        "data_source": dataset.source,
        "actual_rows": len(dataset.actuals),
        "forecast_rows": len(dataset.forecasts),
    }


@router.get("/meta", response_model=schemas.Meta)
def meta(analysis: AnalysisDep):
    """Static facts the UI needs."""
    published = sorted({f.publish_time for f in analysis.dataset.forecasts})
    hour = config.DECISION_DEADLINE_HOUR_LOCAL
    return {
        "delivery_start": config.DELIVERY_START,
        "delivery_end": config.DELIVERY_END,
        "timezone": config.TIMEZONE,
        "decision_deadline_hour_local": hour,
        "decision_deadline_rule": (
            f"For delivery day D, use the latest forecast published at or before "
            f"{hour:02d}:00 {config.TIMEZONE} on D-1."
        ),
        "publish_times": published,
        "publish_times_of_day_utc": sorted({t.strftime("%H:%M") for t in published}),
        "available_horizons": list(config.HORIZONS),
        "max_horizon_hours": config.MAX_HORIZON_HOURS,
    }


@router.get("/series", response_model=list[schemas.SeriesPoint], response_model_exclude_unset=True)
def series(
    analysis: AnalysisDep,
    mode: schemas.Mode = "decision",
    horizon_hours: HorizonParam = None,
    start: date | None = None,
    end: date | None = None,
):
    """Aligned forecast/actual series."""
    _require_horizon(mode, horizon_hours)
    first = start or config.DELIVERY_START
    last = end or config.DELIVERY_END
    _check_date(first)
    _check_date(last)
    if first > last:
        raise HTTPException(422, "start must not be after end")
    return analysis.series(mode, horizon_hours, first, last)


@router.get("/day", response_model=schemas.Day)
def day(analysis: AnalysisDep, delivery_date: date):
    """One delivery day: decision forecast, actuals, vintages and summary."""
    _check_date(delivery_date)
    return analysis.day(delivery_date)


@router.get("/accuracy", response_model=schemas.Accuracy)
def accuracy(
    analysis: AnalysisDep,
    mode: schemas.Mode = "decision",
    horizon_hours: HorizonParam = None,
):
    """Error metrics and breakdowns."""
    _require_horizon(mode, horizon_hours)
    return analysis.accuracy(mode, horizon_hours)


@router.get("/horizon-curve", response_model=list[schemas.HorizonPoint])
def horizon_curve(analysis: AnalysisDep):
    """Error versus forecast horizon."""
    return analysis.horizon_curve


@router.get("/correction/summary", response_model=schemas.CorrectionSummary)
def correction_summary(analysis: AnalysisDep):
    """Out-of-sample comparison of the raw, constant and linear models."""
    return analysis.correction_summary


@router.get("/correction/series", response_model=list[schemas.CorrectionHour])
def correction_series(analysis: AnalysisDep, model: Literal["linear", "constant"] = "linear"):
    """Per-hour walk-forward predictions."""
    return analysis.correction[model].hours


@router.get("/correction/params", response_model=list[schemas.CorrectionParams])
def correction_params(analysis: AnalysisDep):
    """Per-day coefficients of the linear model."""
    return analysis.correction["linear"].params


@router.get("/correction/by-day", response_model=list[schemas.CorrectionDay])
def correction_by_day(analysis: AnalysisDep):
    """Daily MAE of the raw and linear forecasts."""
    return analysis.correction_by_day()


def _data_unavailable(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


def _mount_frontend(application: FastAPI, directory: Path) -> None:
    """Serve built files, falling back to index.html for any other non-/api path."""
    root = directory.resolve()

    @application.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        requested = (root / path).resolve()
        if requested.is_relative_to(root) and requested.is_file():
            return FileResponse(requested)
        return FileResponse(root / "index.html")


def create_app() -> FastAPI:
    """Assemble the application."""
    application = FastAPI(title="WindSight API")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_methods=["GET"],
        allow_headers=["*"],
    )
    application.add_exception_handler(data_store.DataUnavailableError, _data_unavailable)
    application.include_router(router)
    directory = config.static_dir()
    if (directory / "index.html").is_file():
        _mount_frontend(application, directory)  # registered last so /api keeps priority
    return application


app = create_app()
