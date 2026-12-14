from __future__ import annotations

from datetime import date

from app.services.inventory import evaluate_product_inventory
from app.services.optimizer import compute_purchase_plan


def _make_sample_items():
    ref = date(2026, 12, 14)
    crit1 = evaluate_product_inventory(
        "P1", "Urgent Item 1", "Groceries", "pack", "active", "2026-01-01",
        5.0, 20.0, 100.0, 5, "2026-12-14", [10.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
        avg_selling_price=140.0,
    )
    crit2 = evaluate_product_inventory(
        "P2", "Urgent Item 2", "Beverages", "bottle", "active", "2026-01-01",
        10.0, 20.0, 200.0, 4, "2026-12-14", [8.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
        avg_selling_price=260.0,
    )
    disc = evaluate_product_inventory(
        "P3", "Discontinued Item", "Beverages", "bottle", "discontinued", "2025-01-01",
        0.0, 10.0, 50.0, 4, "2026-12-14", [5.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
    )
    no_cost = evaluate_product_inventory(
        "P4", "Missing Cost Item", "Groceries", "pack", "active", "2026-01-01",
        None, None, None, None, None, [5.0] * 30, "Moving Average (7d)", "high", 1.0, ref,
    )
    return [crit1, crit2, disc, no_cost]


def test_budget_scenarios():
    items = _make_sample_items()

    for b in (0.0, 500.0, 5000.0, 10000.0):
        plan = compute_purchase_plan(items, budget=b)
        assert plan.optimized_purchasing_cost <= b
        assert plan.remaining_budget == round(b - plan.optimized_purchasing_cost, 2)
        assert len(plan.excluded_products) == 2
        for a in plan.allocations:
            assert 0 <= a.allocated_qty <= a.required_qty

    zero_plan = compute_purchase_plan(items, budget=0.0)
    assert zero_plan.optimized_purchasing_cost == 0.0
    assert zero_plan.total_allocated_units == 0
    assert zero_plan.unfunded_cost == zero_plan.full_replenishment_cost

    # Excess budget (₹1,00,000) -> funds everything with remaining budget
    rich_plan = compute_purchase_plan(items, budget=100000.0)
    assert rich_plan.optimized_purchasing_cost == rich_plan.full_replenishment_cost
    assert rich_plan.unfunded_cost == 0.0
    assert rich_plan.remaining_budget > 0
