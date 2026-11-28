"""Compose selection and metrics over a dataset, precomputing what is reused."""

from datetime import date, datetime
from functools import cached_property

from . import config, correction, metrics, selection
from .data_store import Dataset


class Analysis:
    """Derived results for one dataset. Expensive parts are computed once."""

    def __init__(self, dataset: Dataset) -> None:
        self.dataset = dataset
        self.index = selection.build_index(dataset.forecasts)
        self.actuals = selection.actuals_by_time(dataset.actuals)
        self.targets = selection.targets_between(
            self.index, config.DELIVERY_START, config.DELIVERY_END, config.LOCAL_TZ
        )
        self.decision = selection.select_decision(
            self.index, self.targets, config.DECISION_DEADLINE_HOUR_LOCAL, config.LOCAL_TZ
        )
        self.decision_pairs = selection.align(self.decision, self.actuals)
        self.offsets = metrics.band_offsets(self.decision_pairs, config.LOCAL_TZ)
        self.decision_accuracy = self._accuracy(self.decision_pairs)

    def pairs(self, mode: str, horizon_hours: int | None) -> list[selection.Pair]:
        """Aligned forecast/actual pairs for a mode."""
        if mode == "decision":
            return self.decision_pairs
        selected = selection.select_horizon(self.index, self.targets, horizon_hours)
        return selection.align(selected, self.actuals)

    def _accuracy(self, pairs: list[selection.Pair]) -> dict:
        return {
            "summary": metrics.summary(pairs),
            "planning_buffer": metrics.planning_buffer(pairs),
            "by_hour": metrics.by_hour(pairs, config.LOCAL_TZ),
            "histogram": metrics.histogram(pairs, config.HISTOGRAM_BIN_MW),
            "by_day": metrics.by_day(pairs, config.LOCAL_TZ),
            "by_forecast_level": metrics.by_forecast_level(pairs, config.FORECAST_LEVEL_BUCKET_MW),
        }

    def accuracy(self, mode: str, horizon_hours: int | None) -> dict:
        """Accuracy report; decision mode is served from cache."""
        if mode == "decision":
            report = self.decision_accuracy
            horizon_hours = None
        else:
            report = self._accuracy(self.pairs(mode, horizon_hours))
        return {"mode": mode, "horizon_hours": horizon_hours, **report}

    @cached_property
    def horizon_curve(self) -> list[dict]:
        """Metrics for each configured horizon."""
        return [metrics.horizon_point(h, self.pairs("horizon", h)) for h in config.HORIZONS]

    @cached_property
    def correction(self) -> dict[str, correction.WalkForward]:
        """Walk-forward results for every model, fitted on the decision-mode pairs."""
        return {m: correction.walk_forward(self.decision_pairs, m) for m in correction.MODELS}

    @cached_property
    def correction_summary(self) -> dict:
        """Model comparison over the identical test hours."""
        models = [
            {"model": name, **metrics.correction_summary(result.hours)}
            for name, result in self.correction.items()
        ]
        rows = {row["model"]: row for row in models}
        days = [p.delivery_date for p in self.correction["linear"].params]

        def improvement(key: str) -> float | None:
            raw, linear = rows["raw"][key], rows["linear"][key]
            return (raw - linear) / raw * 100 if raw else None

        return {
            "test_start": days[0] if days else None,
            "test_end": days[-1] if days else None,
            "test_days": len(days),
            "test_hours": rows["linear"]["count"],
            "min_train_days": config.MIN_TRAIN_DAYS,
            "models": models,
            "mae_improvement_pct": improvement("mae_mw"),
            "rmse_improvement_pct": improvement("rmse_mw"),
        }

    def correction_by_day(self) -> list[dict]:
        """Daily MAE, raw against linear, on the same hours."""
        raw = metrics.by_day(self.correction["raw"].hours, config.LOCAL_TZ)
        linear = metrics.by_day(self.correction["linear"].hours, config.LOCAL_TZ)
        return [
            {
                "delivery_date": r["delivery_date"],
                "count": r["count"],
                "raw_mae_mw": r["mae_mw"],
                "linear_mae_mw": c["mae_mw"],
            }
            for r, c in zip(raw, linear, strict=True)
        ]

    def corrected_day(self, delivery_date: date) -> dict | None:
        """The linear model for one day, or None outside the test range."""
        hours = [h for h in self.correction["linear"].hours if h.delivery_date == delivery_date]
        if not hours:
            return None
        errors = [h.error_mw for h in hours]
        return {
            "model": "linear",
            "buffer_p90_mw": hours[0].buffer_p90_mw,
            "buffer_p95_mw": hours[0].buffer_p95_mw,
            "energy_mwh": sum(h.corrected_mw for h in hours),
            "mae_mw": metrics.mae(errors),
            "bias_mw": metrics.bias(errors),
            "points": [{"start_time": h.start_time, "corrected_mw": h.corrected_mw} for h in hours],
        }

    def band(self, start_time: datetime, forecast_mw: float) -> dict:
        """Uncertainty band fields for a decision forecast point."""
        low, high = metrics.uncertainty_band(start_time, forecast_mw, self.offsets, config.LOCAL_TZ)
        return {"band_low_mw": low, "band_high_mw": high}

    def series(self, mode: str, horizon_hours: int | None, start: date, end: date) -> list[dict]:
        """Aligned points with delivery dates in [start, end]."""
        points = []
        for p in self.pairs(mode, horizon_hours):
            if not start <= p.start_time.astimezone(config.LOCAL_TZ).date() <= end:
                continue
            point = {
                "start_time": p.start_time,
                "actual_mw": p.actual_mw,
                "forecast_mw": p.forecast_mw,
                "publish_time": p.publish_time,
                "lead_time_hours": p.lead_time_hours,
            }
            if mode == "decision":
                point.update(self.band(p.start_time, p.forecast_mw))
            points.append(point)
        return points

    def day(self, delivery_date: date) -> dict:
        """Everything shown for one delivery day."""

        def on_day(moment: datetime) -> bool:
            return moment.astimezone(config.LOCAL_TZ).date() == delivery_date

        decision = [s for s in self.decision if on_day(s.start_time)]
        actuals = [a for a in self.dataset.actuals if on_day(a.start_time)]
        return {
            "delivery_date": delivery_date,
            "decision_deadline": selection.decision_deadline(
                delivery_date, config.DECISION_DEADLINE_HOUR_LOCAL, config.LOCAL_TZ
            ),
            "decision_forecast": [
                {
                    "start_time": s.start_time,
                    "forecast_mw": s.forecast_mw,
                    "publish_time": s.publish_time,
                    "lead_time_hours": s.lead_time_hours,
                    **self.band(s.start_time, s.forecast_mw),
                }
                for s in decision
            ],
            "actuals": [{"start_time": a.start_time, "actual_mw": a.generation} for a in actuals],
            "vintages": self._vintages([t for t in self.targets if on_day(t)]),
            "summary": self._day_summary(decision, actuals),
            "corrected": self.corrected_day(delivery_date),
        }

    def _vintages(self, targets: list[datetime]) -> list[dict]:
        grouped: dict[datetime, list[dict]] = {}
        for target in targets:
            for row in self.index[target].forecasts:
                point = {"start_time": target, "forecast_mw": row.generation}
                grouped.setdefault(row.publish_time, []).append(point)
        return [{"publish_time": t, "points": grouped[t]} for t in sorted(grouped)]

    def _day_summary(self, decision: list[selection.Selected], actuals: list) -> dict:
        errors = [p.error_mw for p in selection.align(decision, self.actuals)]
        # Forecasts are hourly (MW x 1 h); actuals are half-hourly (MW x 0.5 h).
        return {
            "forecast_energy_mwh": sum(s.forecast_mw for s in decision) if decision else None,
            "actual_energy_mwh": sum(a.generation for a in actuals) * 0.5 if actuals else None,
            "mae_mw": metrics.mae(errors),
            "bias_mw": metrics.bias(errors),
            "forecast_hours": len(decision),
            "actual_periods": len(actuals),
            "compared_hours": len(errors),
        }
