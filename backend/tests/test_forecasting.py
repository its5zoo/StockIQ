from __future__ import annotations

import math
from datetime import date, timedelta
import numpy as np

from app.services.forecasting import forecast_product_series


def _dates(n: int) -> list[str]:
    start = date(2026, 7, 1)
    return [(start + timedelta(days=i)).isoformat() for i in range(n)]


def _assert_clean_forecast(resp, horizon: int):
    assert len(resp.forecast) == horizon
    assert math.isfinite(resp.total_predicted_units)
    assert math.isfinite(resp.avg_daily_demand)
    for pt in resp.forecast:
        assert math.isfinite(pt.predicted_units)
        assert pt.predicted_units >= 0.0


def test_constant_increasing_decreasing_seasonal_intermittent():
    n = 90
    d = _dates(n)

    # Constant
    resp_c, _ = forecast_product_series("P1", "Const", "Groceries", "active", d, np.full(n, 10.0), horizon=15)
    _assert_clean_forecast(resp_c, 15)
    assert abs(resp_c.avg_daily_demand - 10.0) < 1.5

    # Increasing
    inc = np.linspace(5.0, 25.0, n)
    resp_i, _ = forecast_product_series("P2", "Inc", "Groceries", "active", d, inc, horizon=15)
    _assert_clean_forecast(resp_i, 15)
    assert resp_i.avg_daily_demand > 15.0

    # Decreasing
    dec = np.linspace(25.0, 5.0, n)
    resp_d, _ = forecast_product_series("P3", "Dec", "Groceries", "active", d, dec, horizon=7)
    _assert_clean_forecast(resp_d, 7)
    assert resp_d.avg_daily_demand < 15.0

    # Weekly seasonal
    seas = np.array([20.0 if i % 7 in (5, 6) else 6.0 for i in range(n)])
    resp_s, _ = forecast_product_series("P4", "Seas", "Beverages", "active", d, seas, horizon=15)
    _assert_clean_forecast(resp_s, 15)
    assert "Seasonal" in resp_s.selected_model or resp_s.mae is not None

    # Intermittent
    inter = np.array([8.0 if i % 5 == 0 else 0.0 for i in range(n)])
    resp_int, _ = forecast_product_series("P5", "Inter", "Household", "active", d, inter, horizon=30)
    _assert_clean_forecast(resp_int, 30)


def test_edge_cases_zero_one_day_none_spikes():
    d30 = _dates(30)

    # All-zero sales
    resp_z, _ = forecast_product_series("PZ", "Zero", "Groceries", "active", d30, np.zeros(30), horizon=15)
    _assert_clean_forecast(resp_z, 15)
    assert resp_z.total_predicted_units == 0.0
    assert resp_z.wape is None

    # One-day history
    resp_1, _ = forecast_product_series("P1D", "OneDay", "Groceries", "active", ["2026-12-14"], np.array([6.0]), horizon=7)
    _assert_clean_forecast(resp_1, 7)
    assert resp_1.reliability == "provisional"
    assert resp_1.uncertainty_available is False

    # No product history
    resp_0, _ = forecast_product_series("P0", "NoHist", "Groceries", "active", [], np.array([]), horizon=15)
    _assert_clean_forecast(resp_0, 15)
    assert resp_0.reliability == "insufficient"
    assert resp_0.total_predicted_units == 0.0

    # Extreme sales spikes
    sp = np.full(45, 5.0)
    sp[15] = 200.0
    sp[30] = 150.0
    resp_sp, _ = forecast_product_series("PSP", "Spike", "Groceries", "active", _dates(45), sp, horizon=15)
    _assert_clean_forecast(resp_sp, 15)
