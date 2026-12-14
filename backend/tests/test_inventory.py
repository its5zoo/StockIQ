from __future__ import annotations

from datetime import date

from app.services.inventory import evaluate_product_inventory


def test_known_inventory_math_benchmark():
    """
    Section 19 known test case:
    Stock: 40, Daily forecast: 12, Lead time: 5, Safety stock: 20, Review period: 7, Unit cost: ₹45.
    """
    item = evaluate_product_inventory(
        product_id="SKU-TEST",
        product_name="Benchmark Product",
        category="Groceries",
        unit="pack",
        product_status="active",
        launch_date="2026-01-01",
        current_stock=40.0,
        reorder_level=30.0,
        unit_cost=45.0,
        supplier_lead_time=5,
        snapshot_date="2026-12-14",
        daily_forecast=[12.0] * 30,
        forecast_model="Moving Average (7d)",
        forecast_reliability="high",
        forecast_mae=2.0,
        reference_date=date(2026, 12, 14),
        review_period_days=7,
        safety_stock_override=20.0,
    )

    assert item.stock_coverage_days == 3.33
    assert item.seven_day_demand == 84.0
    assert item.lead_time_demand == 60.0
    assert item.dynamic_reorder_point == 80.0
    assert item.target_inventory == 164.0
    assert item.recommended_order_qty == 124
    assert item.estimated_order_cost == 5580.0
    assert item.shortage_before_arrival_units == 20.0
    assert item.expedite_recommended is True
    assert item.risk_status == "critical"


def test_inventory_edge_cases():
    ref = date(2026, 12, 14)

    # Zero demand -> no Infinity coverage
    zero_d = evaluate_product_inventory(
        "Z1", "ZeroDemand", "Groceries", "pack", "active", "2026-01-01",
        25.0, 10.0, 50.0, 4, "2026-12-14", [0.0] * 30, "Zero-Demand Baseline", "low", 0.0, ref,
    )
    assert zero_d.stock_coverage_days is None

    # Discontinued -> excluded from replenishment
    disc = evaluate_product_inventory(
        "D1", "Discontinued", "Beverages", "bottle", "discontinued", "2025-01-01",
        10.0, 20.0, 30.0, 4, "2026-12-14", [5.0] * 30, "Moving Average (7d)", "medium", 1.0, ref,
    )
    assert disc.risk_status == "discontinued"
    assert disc.recommended_order_qty == 0

    # Stale snapshot -> warning and withheld stockout date
    stale = evaluate_product_inventory(
        "S1", "Stale", "Groceries", "pack", "active", "2026-01-01",
        5.0, 10.0, 50.0, 4, "2026-11-20", [5.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
    )
    assert stale.snapshot_stale is True
    assert stale.projected_stockout_date is None

    # Missing inventory -> insufficient_data
    miss = evaluate_product_inventory(
        "M1", "MissingInv", "Groceries", "pack", "active", "2026-01-01",
        None, None, None, None, None, [5.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
    )
    assert miss.risk_status == "insufficient_data"
    assert miss.recommended_order_qty == 0

    # Newly launched product with sparse sales -> NOT classified as slow_moving
    new_prod = evaluate_product_inventory(
        "N1", "NewLaunch", "Groceries", "pack", "active", "2026-12-10",
        30.0, 10.0, 95.0, 4, "2026-12-14", [0.2] * 30, "Provisional Mean Estimate", "provisional", None, ref,
        sales_last_30_days=1, days_since_last_sale=2,
    )
    assert new_prod.risk_status != "slow_moving"
