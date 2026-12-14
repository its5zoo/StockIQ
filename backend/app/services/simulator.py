from __future__ import annotations

import pandas as pd

from app.config import settings
from app.models.schemas import (
    SimulateProductDelta,
    SimulateRequest,
    SimulateResponse,
    SimulateScenarioSummary,
)
from app.services.inventory import evaluate_all_inventory
from app.services.optimizer import compute_purchase_plan


def run_simulation(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    req: SimulateRequest,
    forecast_cache: dict | None = None,
) -> SimulateResponse:
    """
    Non-mutating What-If Scenario Simulator comparing baseline vs simulated parameters.
    """
    # Baseline evaluation (default settings + user's budget for apples-to-apples budget check)
    base_items, updated_cache = evaluate_all_inventory(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        review_period_days=settings.REVIEW_PERIOD_DAYS,
        safety_buffer_days=settings.DEFAULT_SAFETY_BUFFER_DAYS,
        demand_multiplier=1.0,
        supplier_delay_days=0,
        forecast_cache=forecast_cache,
    )
    base_plan = compute_purchase_plan(base_items, budget=req.budget)

    # Simulated evaluation (reuse cached forecasts without mutating any DataFrame)
    demand_mult = max(0.05, 1.0 + (req.demand_change_pct / 100.0))
    sim_items, _ = evaluate_all_inventory(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        review_period_days=req.review_period_days,
        safety_buffer_days=req.safety_buffer_days,
        demand_multiplier=demand_mult,
        supplier_delay_days=req.supplier_delay_days,
        forecast_cache=updated_cache,
    )
    sim_plan = compute_purchase_plan(sim_items, budget=req.budget)

    def _summarize(items, plan, rp_days: int) -> SimulateScenarioSummary:
        daily_tot = round(sum(i.forecast_daily_demand for i in items), 2)
        covs = [i.stock_coverage_days for i in items if i.stock_coverage_days is not None]
        avg_cov = round(sum(covs) / len(covs), 2) if covs else None
        return SimulateScenarioSummary(
            expected_daily_demand_total=daily_tot,
            expected_period_demand_total=round(daily_tot * rp_days, 2),
            critical_product_count=sum(1 for i in items if i.risk_status == "critical"),
            low_stock_count=sum(1 for i in items if i.risk_status == "low_stock"),
            total_recommended_order_units=sum(i.recommended_order_qty for i in items),
            full_replenishment_cost=plan.full_replenishment_cost,
            allocated_purchasing_cost=plan.optimized_purchasing_cost,
            unfunded_cost=plan.unfunded_cost,
            remaining_budget=plan.remaining_budget,
            avg_stock_coverage_days=avg_cov,
        )

    base_map = {i.product_id: i for i in base_items}
    sim_alloc_map = {a.product_id: a for a in sim_plan.allocations}

    deltas: list[SimulateProductDelta] = []
    for si in sim_items:
        bi = base_map.get(si.product_id)
        if not bi:
            continue
        alloc = sim_alloc_map.get(si.product_id)
        deltas.append(
            SimulateProductDelta(
                product_id=si.product_id,
                product_name=si.product_name,
                category=si.category,
                current_stock=si.current_stock,
                baseline_daily_demand=bi.forecast_daily_demand,
                simulated_daily_demand=si.forecast_daily_demand,
                baseline_stockout_date=bi.projected_stockout_date,
                simulated_stockout_date=si.projected_stockout_date,
                baseline_order_qty=bi.recommended_order_qty,
                simulated_order_qty=si.recommended_order_qty,
                baseline_risk=bi.risk_status,
                simulated_risk=si.risk_status,
                simulated_allocated_qty=alloc.allocated_qty if alloc else 0,
                simulated_allocated_cost=alloc.allocated_cost if alloc else 0.0,
            )
        )

    deltas.sort(key=lambda d: (-(d.simulated_order_qty - d.baseline_order_qty), -d.simulated_allocated_cost))

    return SimulateResponse(
        baseline=_summarize(base_items, base_plan, settings.REVIEW_PERIOD_DAYS),
        simulated=_summarize(sim_items, sim_plan, req.review_period_days),
        product_deltas=deltas,
        assumptions=[
            f"Demand multiplier applied uniformly across active SKUs: {demand_mult:.2f}x ({req.demand_change_pct:+.0f}%).",
            f"Supplier delivery delay added to every SKU's lead time: +{req.supplier_delay_days} day(s).",
            f"Purchasing review period set to {req.review_period_days} day(s) with {req.safety_buffer_days} day(s) safety stock buffer.",
            f"Available purchase budget constraint: ₹{req.budget:,.2f}.",
            "Simulation runs on in-memory copies and never mutates uploaded sales or inventory records.",
        ],
        mutated_original_data=False,
    )
