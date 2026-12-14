from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Optional
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import SimpleExpSmoothing

from app.models.schemas import ForecastPoint, ForecastResponse

SUPPORTED_HORIZONS = {7, 15, 30}


def _safe_float(val: float, default: float = 0.0) -> float:
    if val is None or not math.isfinite(float(val)):
        return default
    return float(val)


def _naive_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    last_val = max(0.0, float(train[-1])) if len(train) > 0 else 0.0
    return np.full(horizon, last_val, dtype=float)


def _moving_average_forecast(train: np.ndarray, horizon: int, window: int = 7) -> np.ndarray:
    if len(train) == 0:
        return np.zeros(horizon, dtype=float)
    w = min(window, len(train))
    avg = max(0.0, float(np.mean(train[-w:])))
    return np.full(horizon, avg, dtype=float)


def _exp_smoothing_forecast(train: np.ndarray, horizon: int) -> np.ndarray:
    if len(train) < 6 or np.all(train == train[0]):
        return _moving_average_forecast(train, horizon, window=min(7, len(train)))
    try:
        model = SimpleExpSmoothing(train, initialization_method="estimated")
        fit = model.fit(optimized=True)
        preds = fit.forecast(horizon)
        preds = np.array([max(0.0, _safe_float(x)) for x in preds], dtype=float)
        return preds
    except Exception:
        # Fallback exponential weighted average
        alpha = 0.3
        level = float(train[0])
        for x in train[1:]:
            level = alpha * float(x) + (1.0 - alpha) * level
        return np.full(horizon, max(0.0, level), dtype=float)


def _seasonal_naive_weekly(train: np.ndarray, horizon: int) -> np.ndarray:
    """Use mean of recent matching weekdays (up to 4 weeks) for weekly seasonality."""
    if len(train) < 7:
        return _moving_average_forecast(train, horizon)
    preds = []
    n = len(train)
    for h in range(horizon):
        # Step h corresponds to index (n + h) mod 7
        target_mod = (n + h) % 7
        matching = [train[idx] for idx in range(target_mod, n, 7)]
        recent_matching = matching[-4:] if len(matching) > 4 else matching
        preds.append(max(0.0, float(np.mean(recent_matching))))
    return np.array(preds, dtype=float)


def _intermittent_croston_sba(train: np.ndarray, horizon: int, alpha: float = 0.2) -> np.ndarray:
    """Syntetos-Boylan Approximation (SBA) for intermittent demand series."""
    non_zero_indices = np.where(train > 0)[0]
    if len(non_zero_indices) == 0:
        return np.zeros(horizon, dtype=float)
    if len(non_zero_indices) == 1:
        rate = float(train[non_zero_indices[0]]) / max(1, len(train))
        return np.full(horizon, max(0.0, rate), dtype=float)

    z = float(train[non_zero_indices[0]])
    p = float(non_zero_indices[0] + 1)
    last_idx = int(non_zero_indices[0])

    for idx in non_zero_indices[1:]:
        interval = float(idx - last_idx)
        demand = float(train[idx])
        z = alpha * demand + (1.0 - alpha) * z
        p = alpha * interval + (1.0 - alpha) * p
        last_idx = int(idx)

    # Bias-corrected SBA rate
    rate = (1.0 - alpha / 2.0) * (z / max(1.0, p))
    return np.full(horizon, max(0.0, rate), dtype=float)


def _compute_metrics(actual: np.ndarray, pred: np.ndarray) -> tuple[float, Optional[float]]:
    mae = float(np.mean(np.abs(actual - pred)))
    denom = float(np.sum(np.abs(actual)))
    wape = round(float(np.sum(np.abs(actual - pred)) / denom) * 100.0, 2) if denom > 0 else None
    return round(mae, 3), wape


def build_product_daily_series(
    product_id: str,
    sales_df: pd.DataFrame,
    global_end_date: Optional[str] = None,
    launch_date: Optional[str] = None,
) -> tuple[list[str], np.ndarray]:
    """Build chronological continuous daily quantity series up to global_end_date."""
    if sales_df.empty:
        return [], np.array([], dtype=float)

    psales = sales_df[sales_df["product_id"] == product_id]
    if psales.empty:
        return [], np.array([], dtype=float)

    first_sale = str(psales["date"].min())
    if launch_date and launch_date > first_sale:
        start_str = first_sale
    else:
        start_str = first_sale

    end_str = global_end_date or str(sales_df["date"].max())
    if end_str < start_str:
        end_str = str(psales["date"].max())

    d0 = date.fromisoformat(start_str)
    d1 = date.fromisoformat(end_str)
    num_days = (d1 - d0).days + 1
    dates = [(d0 + timedelta(days=i)).isoformat() for i in range(num_days)]

    daily_map = psales.groupby("date")["quantity"].sum().to_dict()
    values = np.array([max(0.0, _safe_float(daily_map.get(d, 0.0))) for d in dates], dtype=float)
    return dates, values


def forecast_product_series(
    product_id: str,
    product_name: str,
    category: str,
    status: str,
    dates: list[str],
    values: np.ndarray,
    horizon: int = 15,
    min_internal_days: Optional[int] = None,
) -> tuple[ForecastResponse, list[float]]:
    """
    Forecast daily demand for `horizon` days (and optionally return an extended daily
    forecast vector of length `max(horizon, min_internal_days)` for lead-time + review-period inventory math).
    """
    internal_len = max(horizon, min_internal_days or horizon)
    n = len(values)

    limitations = [
        "Observed historical sales may understate true demand during past stockout periods (demand censorship)."
    ]

    # Case 1: No historical sales
    if n == 0:
        last_date = date.today()
        f_points = [
            ForecastPoint(
                date=(last_date + timedelta(days=i + 1)).isoformat(),
                predicted_units=0.0,
                lower_bound=None,
                upper_bound=None,
            )
            for i in range(horizon)
        ]
        resp = ForecastResponse(
            product_id=product_id,
            product_name=product_name,
            category=category,
            status=status,
            horizon=horizon,
            selected_model="Insufficient Data",
            total_predicted_units=0.0,
            avg_daily_demand=0.0,
            mae=None,
            wape=None,
            reliability="insufficient",
            reliability_reason="No historical sales records found for this product.",
            uncertainty_available=False,
            reasoning=[
                "No historical sales transactions exist for this product.",
                "Automatic demand extrapolation is suppressed to avoid fabricating numeric demand.",
            ],
            limitations=limitations + ["Cannot compute backtest error without historical observations."],
            historical=[],
            forecast=f_points,
        )
        return resp, [0.0] * internal_len

    last_date = date.fromisoformat(dates[-1])
    historical = [
        {"date": dates[i], "units": round(float(values[i]), 2)}
        for i in range(n)
    ]

    # Case 2: All-zero sales
    if float(np.sum(values)) == 0.0:
        f_points = [
            ForecastPoint(
                date=(last_date + timedelta(days=i + 1)).isoformat(),
                predicted_units=0.0,
                lower_bound=None,
                upper_bound=None,
            )
            for i in range(horizon)
        ]
        resp = ForecastResponse(
            product_id=product_id,
            product_name=product_name,
            category=category,
            status=status,
            horizon=horizon,
            selected_model="Zero-Demand Baseline",
            total_predicted_units=0.0,
            avg_daily_demand=0.0,
            mae=0.0,
            wape=None,
            reliability="low",
            reliability_reason="All recorded historical days have zero sales units.",
            uncertainty_available=False,
            reasoning=[
                f"Evaluated {n} historical day(s) with 0 total units sold.",
                "WAPE is omitted because cumulative actual demand is zero.",
            ],
            limitations=limitations,
            historical=historical,
            forecast=f_points,
        )
        return resp, [0.0] * internal_len

    # Case 3: Limited data (< 14 days, including 1-day history)
    if n < 14:
        avg_val = max(0.0, float(np.mean(values)))
        preds_internal = [round(avg_val, 3)] * internal_len
        f_points = [
            ForecastPoint(
                date=(last_date + timedelta(days=i + 1)).isoformat(),
                predicted_units=round(avg_val, 2),
                lower_bound=None,
                upper_bound=None,
            )
            for i in range(horizon)
        ]
        resp = ForecastResponse(
            product_id=product_id,
            product_name=product_name,
            category=category,
            status=status,
            horizon=horizon,
            selected_model="Provisional Mean Estimate",
            total_predicted_units=round(avg_val * horizon, 2),
            avg_daily_demand=round(avg_val, 2),
            mae=None,
            wape=None,
            reliability="provisional",
            reliability_reason=f"Only {n} day(s) of sales history available (minimum 14 days needed for chronological backtesting).",
            uncertainty_available=False,
            reasoning=[
                f"Provisional daily estimate ({avg_val:.2f} units/day) computed from {n} available day(s).",
                "Uncertainty bounds are withheld because sample size is insufficient for residual error modeling.",
            ],
            limitations=limitations + ["Limited history; monitor early demand closely before locking large orders."],
            historical=historical,
            forecast=f_points,
        )
        return resp, preds_internal

    # Case 4: Sufficient data (>= 14 days) -> Chronological validation (no leakage)
    zero_ratio = float(np.mean(values == 0))
    eval_len = min(horizon, max(7, n // 5))
    if n - eval_len < 7:
        eval_len = max(3, n // 4)
    train = values[:-eval_len]
    test = values[-eval_len:]

    candidates: dict[str, Any] = {
        "Naive": _naive_forecast,
        "Moving Average (7d)": lambda tr, h: _moving_average_forecast(tr, h, window=7),
        "Exponential Smoothing": _exp_smoothing_forecast,
    }
    if len(train) >= 21:
        candidates["Seasonal Naive (Weekly)"] = _seasonal_naive_weekly
    if zero_ratio >= 0.40:
        candidates["Intermittent Demand (SBA)"] = _intermittent_croston_sba

    scores: list[tuple[str, float, Optional[float], np.ndarray]] = []
    for name, fn in candidates.items():
        preds = fn(train, eval_len)
        preds = np.nan_to_num(preds, nan=0.0, posinf=0.0, neginf=0.0)
        preds = np.maximum(0.0, preds)
        mae, wape = _compute_metrics(test, preds)
        scores.append((name, mae, wape, preds))

    scores.sort(key=lambda item: (item[1], item[2] if item[2] is not None else 9999.0))
    best_name, best_mae, best_wape, best_val_preds = scores[0]
    best_fn = candidates[best_name]

    # Refit best model on full history
    full_preds = best_fn(values, internal_len)
    full_preds = np.nan_to_num(full_preds, nan=0.0, posinf=0.0, neginf=0.0)
    full_preds = np.maximum(0.0, full_preds)

    # Residual std from chronological validation for defensible uncertainty intervals
    residuals = test - best_val_preds
    res_std = float(np.std(residuals)) if len(residuals) >= 5 else 0.0
    uncertainty_ok = len(residuals) >= 7 and math.isfinite(res_std) and res_std > 0

    f_points: list[ForecastPoint] = []
    for i in range(horizon):
        p_val = round(float(full_preds[i]), 2)
        if uncertainty_ok:
            # 80% interval (~1.28 * sigma * modest horizon growth)
            band = 1.28 * res_std * math.sqrt(1.0 + (i / max(7, horizon)))
            lo = round(max(0.0, p_val - band), 2)
            hi = round(p_val + band, 2)
        else:
            lo, hi = None, None
        f_points.append(
            ForecastPoint(
                date=(last_date + timedelta(days=i + 1)).isoformat(),
                predicted_units=p_val,
                lower_bound=lo,
                upper_bound=hi,
            )
        )

    total_pred = round(float(np.sum(full_preds[:horizon])), 2)
    avg_daily = round(total_pred / horizon, 2)

    if best_wape is not None and best_wape <= 25.0 and n >= 45:
        reliability = "high"
        rel_reason = f"Chronological backtest over last {eval_len} days achieved WAPE {best_wape:.1f}% (MAE {best_mae:.2f} units/day)."
    elif best_wape is not None and best_wape <= 50.0 and n >= 21:
        reliability = "medium"
        rel_reason = f"Chronological backtest over last {eval_len} days achieved WAPE {best_wape:.1f}% (MAE {best_mae:.2f} units/day)."
    else:
        reliability = "low"
        wape_txt = f"WAPE {best_wape:.1f}%" if best_wape is not None else "WAPE N/A (zero-volume holdout)"
        rel_reason = f"High demand variability or sparse sales ({wape_txt}, MAE {best_mae:.2f} units/day)."

    ranking_str = ", ".join(f"{nm}: MAE {m:.2f}" for nm, m, _, _ in scores[:3])
    reasoning = [
        f"Selected '{best_name}' via chronological holdout validation on the last {eval_len} days (no random split, no leakage).",
        f"Model comparison (top candidates): {ranking_str}.",
        f"Refit on all {n} days to forecast {horizon} days ahead (avg {avg_daily:.2f} units/day).",
    ]
    if zero_ratio >= 0.40:
        reasoning.append(f"Intermittent pattern detected ({zero_ratio*100:.0f}% zero-sale days); SBA intermittent model included.")

    resp = ForecastResponse(
        product_id=product_id,
        product_name=product_name,
        category=category,
        status=status,
        horizon=horizon,
        selected_model=best_name,
        total_predicted_units=total_pred,
        avg_daily_demand=avg_daily,
        mae=best_mae,
        wape=best_wape,
        reliability=reliability,
        reliability_reason=rel_reason,
        uncertainty_available=uncertainty_ok,
        reasoning=reasoning,
        limitations=limitations,
        historical=historical,
        forecast=f_points,
    )
    return resp, [float(x) for x in full_preds]


def forecast_product(
    product_id: str,
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    horizon: int = 15,
    min_internal_days: Optional[int] = None,
) -> tuple[ForecastResponse, list[float]]:
    prow = products_df[products_df["product_id"] == product_id]
    if prow.empty:
        raise KeyError(f"Unknown product_id '{product_id}'")
    rec = prow.iloc[0]
    global_end = str(sales_df["date"].max()) if not sales_df.empty else None
    dates, values = build_product_daily_series(
        product_id=product_id,
        sales_df=sales_df,
        global_end_date=global_end,
        launch_date=rec.get("launch_date"),
    )
    return forecast_product_series(
        product_id=product_id,
        product_name=str(rec["product_name"]),
        category=str(rec["category"]),
        status=str(rec["status"]),
        dates=dates,
        values=values,
        horizon=horizon,
        min_internal_days=min_internal_days,
    )
