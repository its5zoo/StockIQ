from __future__ import annotations

import math
from typing import Any, Optional

from app.models.schemas import (
    InventoryItem,
    PurchaseAllocationItem,
    PurchasePlanResponse,
)

RELIABILITY_WEIGHT = {
    "high": 1.0,
    "medium": 0.9,
    "low": 0.75,
    "provisional": 0.65,
    "insufficient": 0.0,
}

RISK_URGENCY_BASE = {
    "critical": 100.0,
    "low_stock": 60.0,
    "healthy": 20.0,
    "overstock": 0.0,
    "slow_moving": 0.0,
    "insufficient_data": 0.0,
    "discontinued": 0.0,
}


def compute_purchase_plan(
    inventory_items: list[InventoryItem],
    budget: float,
    category: Optional[str] = None,
    include_only_risk: bool = False,
) -> PurchasePlanResponse:
    """
    Deterministic risk-based budget-aware replenishment planner (INR).
    Heuristic prioritization — never exceeds budget, prevents unsafe allocations.
    """
    safe_budget = max(0.0, float(budget))
    excluded: list[dict[str, Any]] = []
    candidates: list[tuple[float, InventoryItem]] = []

    for item in inventory_items:
        if category and category.lower() != "all" and item.category != category:
            continue

        if item.product_status == "discontinued":
            excluded.append({
                "product_id": item.product_id,
                "product_name": item.product_name,
                "reason": "Discontinued SKU excluded from purchasing.",
            })
            continue

        if item.unit_cost is None or item.unit_cost <= 0 or item.current_stock is None:
            excluded.append({
                "product_id": item.product_id,
                "product_name": item.product_name,
                "reason": "Missing or invalid unit_cost/inventory data; excluded to prevent unsafe allocation.",
            })
            continue

        if item.forecast_reliability == "insufficient" or item.risk_status == "insufficient_data":
            excluded.append({
                "product_id": item.product_id,
                "product_name": item.product_name,
                "reason": "Insufficient historical demand evidence for automated replenishment.",
            })
            continue

        if item.recommended_order_qty <= 0:
            continue

        if include_only_risk and item.risk_status not in ("critical", "low_stock"):
            continue

        # Deterministic multi-factor priority score
        urgency = RISK_URGENCY_BASE.get(item.risk_status, 10.0)
        if item.days_until_stockout is not None:
            urgency += max(0.0, (21.0 - min(21.0, float(item.days_until_stockout))) * 3.0)
        shortage_component = min(40.0, float(item.shortage_before_arrival_units) * 0.8)
        lead_component = min(20.0, float(item.supplier_lead_time or 0) * 1.5)
        margin_val = item.estimated_unit_margin if (item.estimated_unit_margin is not None and item.estimated_unit_margin > 0) else 0.0
        margin_component = min(25.0, margin_val * 0.08)
        importance_component = min(20.0, float(item.forecast_daily_demand) * 1.2)
        rel_weight = RELIABILITY_WEIGHT.get(item.forecast_reliability, 0.7)

        raw_score = urgency + shortage_component + lead_component + margin_component + importance_component
        priority_score = round(raw_score * rel_weight, 2)
        candidates.append((priority_score, item))

    # Sort descending by priority score, then shorter days_until_stockout, then higher unit margin
    candidates.sort(
        key=lambda tup: (
            -tup[0],
            tup[1].days_until_stockout if tup[1].days_until_stockout is not None else 9999,
            -(tup[1].estimated_unit_margin or 0.0),
            tup[1].product_id,
        )
    )

    remaining = safe_budget
    allocations: list[PurchaseAllocationItem] = []
    full_cost = 0.0
    optimized_cost = 0.0
    total_req_units = 0
    total_alloc_units = 0
    fully_funded_count = 0
    partially_funded_count = 0
    unfunded_count = 0

    for rank, (score, item) in enumerate(candidates, start=1):
        req_qty = int(max(0, item.recommended_order_qty))
        unit_cost = float(item.unit_cost)
        item_full_cost = round(req_qty * unit_cost, 2)
        full_cost += item_full_cost
        total_req_units += req_qty

        if remaining <= 0.0 or unit_cost <= 0.0:
            alloc_qty = 0
        else:
            max_affordable = int(math.floor((remaining + 1e-9) / unit_cost))
            alloc_qty = min(req_qty, max(0, max_affordable))

        alloc_cost = round(alloc_qty * unit_cost, 2)
        # Guard floating-point overshoot strictly
        while alloc_qty > 0 and round(optimized_cost + alloc_cost, 2) > round(safe_budget, 2):
            alloc_qty -= 1
            alloc_cost = round(alloc_qty * unit_cost, 2)

        remaining = round(max(0.0, safe_budget - (optimized_cost + alloc_cost)), 2)
        optimized_cost = round(optimized_cost + alloc_cost, 2)
        total_alloc_units += alloc_qty
        unfunded_qty = req_qty - alloc_qty

        if alloc_qty == req_qty:
            alloc_status = "fully_funded"
            fully_funded_count += 1
        elif alloc_qty > 0:
            alloc_status = "partially_funded"
            partially_funded_count += 1
        else:
            alloc_status = "unfunded"
            unfunded_count += 1

        reason_parts = [f"Priority #{rank} (score {score:.1f})"]
        if item.days_until_stockout is not None:
            reason_parts.append(f"projected stockout in {item.days_until_stockout}d")
        if item.shortage_before_arrival_units > 0:
            reason_parts.append(f"{item.shortage_before_arrival_units:.0f} short before {item.supplier_lead_time}d arrival")
        if alloc_status == "partially_funded":
            reason_parts.append(f"partially funded {alloc_qty}/{req_qty} due to remaining budget")
        elif alloc_status == "unfunded":
            reason_parts.append("deferred due to budget exhaustion")

        allocations.append(
            PurchaseAllocationItem(
                priority_rank=rank,
                product_id=item.product_id,
                product_name=item.product_name,
                category=item.category,
                risk_status=item.risk_status,
                current_stock=float(item.current_stock or 0.0),
                forecast_daily_demand=item.forecast_daily_demand,
                supplier_lead_time=int(item.supplier_lead_time or 0),
                days_until_stockout=item.days_until_stockout,
                unit_cost=round(unit_cost, 2),
                estimated_unit_margin=item.estimated_unit_margin,
                required_qty=req_qty,
                allocated_qty=alloc_qty,
                unfunded_qty=unfunded_qty,
                allocated_cost=alloc_cost,
                full_required_cost=item_full_cost,
                priority_score=score,
                allocation_status=alloc_status,
                explanation="; ".join(reason_parts) + ".",
            )
        )

    unfunded_cost = round(max(0.0, full_cost - optimized_cost), 2)
    return PurchasePlanResponse(
        available_budget=round(safe_budget, 2),
        full_replenishment_cost=round(full_cost, 2),
        optimized_purchasing_cost=round(optimized_cost, 2),
        remaining_budget=round(max(0.0, safe_budget - optimized_cost), 2),
        unfunded_cost=unfunded_cost,
        total_required_units=total_req_units,
        total_allocated_units=total_alloc_units,
        total_unfunded_units=total_req_units - total_alloc_units,
        products_prioritized_count=len(allocations),
        fully_funded_count=fully_funded_count,
        partially_funded_count=partially_funded_count,
        unfunded_count=unfunded_count,
        excluded_products=excluded,
        allocations=allocations,
        assumptions=[
            "Individual units are assumed (minimum order quantities / pack sizes are not specified in uploaded CSVs).",
            "Inventory position equals current stock (incoming open POs and reserved stock are unavailable).",
            "Unit gross margin uses current unit_cost and historical average selling price.",
        ],
        disclaimer=(
            "Allocations use a deterministic risk-and-margin heuristic for fast decision support; "
            "this is not claimed to be a mathematically optimal knapsack solution."
        ),
    )
