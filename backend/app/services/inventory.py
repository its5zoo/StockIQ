from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any, Optional
import pandas as pd

from app.config import settings
from app.models.schemas import InventoryItem
from app.services.forecasting import build_product_daily_series, forecast_product_series


def evaluate_product_inventory(
    product_id: str,
    product_name: str,
    category: str,
    unit: str,
    product_status: str,
    launch_date: Optional[str],
    current_stock: Optional[float],
    reorder_level: Optional[float],
    unit_cost: Optional[float],
    supplier_lead_time: Optional[int],
    snapshot_date: Optional[str],
    daily_forecast: list[float],
    forecast_model: str,
    forecast_reliability: str,
    forecast_mae: Optional[float],
    reference_date: date,
    review_period_days: int = 7,
    safety_buffer_days: Optional[int] = None,
    safety_stock_override: Optional[float] = None,
    avg_selling_price: Optional[float] = None,
    sales_last_30_days: int = 0,
    days_since_last_sale: Optional[int] = None,
) -> InventoryItem:
    warnings: list[str] = []
    status_norm = (product_status or "active").lower()

    is_new_product = False
    if launch_date:
        try:
            ld = date.fromisoformat(launch_date)
            if (reference_date - ld).days <= settings.NEW_PRODUCT_GRACE_DAYS:
                is_new_product = True
        except ValueError:
            pass

    # Missing inventory guard
    if current_stock is None or unit_cost is None or supplier_lead_time is None:
        warnings.append("Missing or incomplete inventory snapshot; replenishment and coverage cannot be safely computed.")
        return InventoryItem(
            product_id=product_id,
            product_name=product_name,
            category=category,
            unit=unit,
            product_status=status_norm,
            launch_date=launch_date,
            current_stock=current_stock,
            reorder_level=reorder_level,
            unit_cost=unit_cost,
            supplier_lead_time=supplier_lead_time,
            snapshot_date=snapshot_date,
            snapshot_stale=True,
            snapshot_warning="Missing inventory record.",
            inventory_value=None,
            forecast_daily_demand=0.0,
            forecast_model=forecast_model,
            forecast_reliability=forecast_reliability,
            lead_time_demand=0.0,
            safety_stock=0.0,
            safety_stock_method="Unavailable",
            dynamic_reorder_point=0.0,
            target_inventory=0.0,
            stock_coverage_days=None,
            stock_coverage_note="Missing inventory data",
            projected_stockout_date=None,
            days_until_stockout=None,
            shortage_before_arrival_units=0.0,
            expedite_recommended=False,
            recommended_order_qty=0,
            estimated_order_cost=None,
            excess_stock_units=0.0,
            excess_stock_value=0.0,
            risk_status="discontinued" if status_norm == "discontinued" else "insufficient_data",
            warnings=warnings,
            recommended_action="Upload valid inventory snapshot for this SKU.",
            explanation="Inventory snapshot is missing or incomplete.",
            avg_selling_price=avg_selling_price,
            estimated_unit_margin=None,
            sales_last_30_days=sales_last_30_days,
            days_since_last_sale=days_since_last_sale,
        )

    # Snapshot staleness check
    snapshot_stale = False
    snapshot_warning = None
    if snapshot_date:
        try:
            snap_dt = date.fromisoformat(snapshot_date)
            age_days = (reference_date - snap_dt).days
            if age_days > settings.STALE_SNAPSHOT_DAYS:
                snapshot_stale = True
                snapshot_warning = f"Inventory snapshot is {age_days} days old (last updated {snapshot_date}); exact stockout date withheld."
                warnings.append(snapshot_warning)
        except ValueError:
            snapshot_stale = True
            snapshot_warning = "Invalid snapshot date format."
            warnings.append(snapshot_warning)
    else:
        snapshot_stale = True
        snapshot_warning = "Missing snapshot date."
        warnings.append(snapshot_warning)

    inv_val = round(float(current_stock) * float(unit_cost), 2)
    est_unit_margin = round(float(avg_selling_price) - float(unit_cost), 2) if avg_selling_price is not None else None

    # Discontinued product handling
    if status_norm == "discontinued":
        warnings.append("Product is discontinued and excluded from automatic replenishment.")
        avg_d = round(sum(daily_forecast[:max(1, review_period_days)]) / max(1, min(len(daily_forecast), review_period_days)), 2) if daily_forecast else 0.0
        cov = round(current_stock / avg_d, 2) if avg_d > 0 else None
        return InventoryItem(
            product_id=product_id,
            product_name=product_name,
            category=category,
            unit=unit,
            product_status=status_norm,
            launch_date=launch_date,
            current_stock=round(current_stock, 2),
            reorder_level=reorder_level,
            unit_cost=round(unit_cost, 2),
            supplier_lead_time=supplier_lead_time,
            snapshot_date=snapshot_date,
            snapshot_stale=snapshot_stale,
            snapshot_warning=snapshot_warning,
            inventory_value=inv_val,
            forecast_daily_demand=avg_d,
            forecast_model=forecast_model,
            forecast_reliability=forecast_reliability,
            lead_time_demand=0.0,
            safety_stock=0.0,
            safety_stock_method="Excluded (Discontinued)",
            dynamic_reorder_point=0.0,
            target_inventory=0.0,
            stock_coverage_days=cov,
            stock_coverage_note="Discontinued SKU" if cov is None else f"~{cov:.1f} days on hand",
            projected_stockout_date=None,
            days_until_stockout=None,
            shortage_before_arrival_units=0.0,
            expedite_recommended=False,
            recommended_order_qty=0,
            estimated_order_cost=0.0,
            excess_stock_units=round(current_stock, 2),
            excess_stock_value=inv_val,
            risk_status="discontinued",
            warnings=warnings,
            recommended_action="Clear remaining stock via markdown or bundle; do not reorder.",
            explanation="Discontinued products are excluded from replenishment recommendations.",
            avg_selling_price=avg_selling_price,
            estimated_unit_margin=est_unit_margin,
            sales_last_30_days=sales_last_30_days,
            days_since_last_sale=days_since_last_sale,
        )

    # Insufficient forecast data handling
    if forecast_reliability == "insufficient":
        warnings.append("Insufficient historical sales to project reliable demand or stockout date.")
        return InventoryItem(
            product_id=product_id,
            product_name=product_name,
            category=category,
            unit=unit,
            product_status=status_norm,
            launch_date=launch_date,
            current_stock=round(current_stock, 2),
            reorder_level=reorder_level,
            unit_cost=round(unit_cost, 2),
            supplier_lead_time=supplier_lead_time,
            snapshot_date=snapshot_date,
            snapshot_stale=snapshot_stale,
            snapshot_warning=snapshot_warning,
            inventory_value=inv_val,
            forecast_daily_demand=0.0,
            forecast_model=forecast_model,
            forecast_reliability=forecast_reliability,
            lead_time_demand=0.0,
            safety_stock=0.0,
            safety_stock_method="Unavailable (Insufficient Demand History)",
            dynamic_reorder_point=0.0,
            target_inventory=0.0,
            stock_coverage_days=None,
            stock_coverage_note="Insufficient demand evidence",
            projected_stockout_date=None,
            days_until_stockout=None,
            shortage_before_arrival_units=0.0,
            expedite_recommended=False,
            recommended_order_qty=0,
            estimated_order_cost=0.0,
            excess_stock_units=0.0,
            excess_stock_value=0.0,
            risk_status="insufficient_data",
            warnings=warnings,
            recommended_action="Collect initial sales data or review SKU launch status before automated ordering.",
            explanation="No historical sales data available; mathematical replenishment is withheld.",
            avg_selling_price=avg_selling_price,
            estimated_unit_margin=est_unit_margin,
            sales_last_30_days=sales_last_30_days,
            days_since_last_sale=days_since_last_sale,
        )

    lt = max(0, int(supplier_lead_time))
    rp = max(1, int(review_period_days))
    needed_len = max(1, lt + rp)

    # Extend forecast vector if needed
    f_vec = list(daily_forecast)
    if len(f_vec) < needed_len:
        tail = f_vec[-1] if f_vec else 0.0
        f_vec.extend([tail] * (needed_len - len(f_vec)))

    horizon_window = f_vec[:needed_len]
    avg_daily = sum(horizon_window) / len(horizon_window) if horizon_window else 0.0
    avg_daily_rounded = round(avg_daily, 2)

    seven_day_vec = f_vec[:7] if len(f_vec) >= 7 else (f_vec + [avg_daily] * (7 - len(f_vec)))
    seven_day_demand = round(sum(seven_day_vec), 2)
    lead_time_demand = round(sum(f_vec[:lt]), 2) if lt > 0 else 0.0
    horizon_demand = round(sum(f_vec[:lt + rp]), 2)

    # Safety stock calculation
    if safety_stock_override is not None:
        safety_stock = round(max(0.0, float(safety_stock_override)), 2)
        ss_method = "Configured safety stock override"
    elif safety_buffer_days is not None:
        safety_stock = round(max(0.0, avg_daily * float(safety_buffer_days)), 2)
        ss_method = f"Scenario buffer ({safety_buffer_days} days of expected demand)"
    elif forecast_mae is not None and forecast_mae > 0 and lt > 0:
        safety_stock = round(max(1.0, 1.28 * float(forecast_mae) * math.sqrt(lt)), 2)
        ss_method = f"Forecast error variability (1.28 * MAE {forecast_mae:.2f} * sqrt({lt}))"
    else:
        buf_days = settings.DEFAULT_SAFETY_BUFFER_DAYS
        safety_stock = round(max(0.0, avg_daily * buf_days), 2)
        ss_method = f"Configurable buffer ({buf_days} days demand)"

    dynamic_rop = round(lead_time_demand + safety_stock, 2)
    target_inv = round(horizon_demand + safety_stock, 2)

    # Stock coverage
    if avg_daily > 0:
        stock_coverage_days = round(current_stock / avg_daily, 2)
        coverage_note = f"{stock_coverage_days:.2f} days at {avg_daily:.2f} units/day"
    else:
        stock_coverage_days = None
        coverage_note = "No projected depletion (zero forecast demand)"

    # Projected stockout walk
    projected_stockout_date: Optional[str] = None
    days_until_stockout: Optional[int] = None
    if avg_daily > 0:
        if current_stock <= 0:
            days_until_stockout = 0
            if not snapshot_stale:
                projected_stockout_date = reference_date.isoformat()
        else:
            cum = 0.0
            # Search up to 180 days forward
            ext = list(f_vec)
            tail_d = ext[-1] if ext else avg_daily
            if len(ext) < 180:
                ext.extend([tail_d] * (180 - len(ext)))
            for d_idx, d_pred in enumerate(ext, start=1):
                cum += d_pred
                if cum >= current_stock:
                    days_until_stockout = d_idx
                    if not snapshot_stale:
                        projected_stockout_date = (reference_date + timedelta(days=d_idx)).isoformat()
                    break

    shortage_before_arrival = round(max(0.0, lead_time_demand - current_stock), 2)
    expedite_recommended = bool(
        avg_daily > 0
        and days_until_stockout is not None
        and lt > 0
        and days_until_stockout < lt
    )

    # Evaluate against both business reorder_level and dynamic ROP
    below_static_rop = reorder_level is not None and current_stock <= reorder_level
    below_dynamic_rop = current_stock <= dynamic_rop

    if below_static_rop:
        warnings.append(f"Current stock ({current_stock:.0f}) is at or below static reorder_level ({reorder_level:.0f}).")
    if below_dynamic_rop and dynamic_rop > 0:
        warnings.append(f"Current stock ({current_stock:.0f}) is below dynamic reorder point ({dynamic_rop:.1f}).")
    if expedite_recommended:
        warnings.append(
            f"Projected stockout in {days_until_stockout} day(s) occurs before {lt}-day supplier lead time; estimated shortage of {shortage_before_arrival:.0f} units before normal arrival."
        )

    # Recommended order quantity
    raw_order = max(0.0, target_inv - current_stock)
    recommended_order_qty = int(math.ceil(raw_order)) if raw_order > 0 else 0
    estimated_order_cost = round(recommended_order_qty * unit_cost, 2)

    # Excess stock calculation
    excess_units = round(max(0.0, current_stock - target_inv), 2)
    excess_val = round(excess_units * unit_cost, 2)

    # Slow-moving check (protect newly launched products!)
    is_slow_moving = False
    if not is_new_product and avg_daily < 0.35 and (
        (days_since_last_sale is not None and days_since_last_sale >= settings.SLOW_MOVING_DAYS)
        or sales_last_30_days <= 2
    ):
        is_slow_moving = True

    # Classify risk status
    if current_stock <= 0 and avg_daily > 0:
        risk_status = "critical"
    elif expedite_recommended or (days_until_stockout is not None and days_until_stockout <= max(2, lt)):
        risk_status = "critical"
    elif below_dynamic_rop or below_static_rop:
        risk_status = "low_stock"
    elif is_slow_moving and current_stock > 0:
        risk_status = "slow_moving"
    elif excess_units > max(10.0, target_inv * 0.6) and (stock_coverage_days is None or stock_coverage_days >= 30.0):
        risk_status = "overstock"
    else:
        risk_status = "healthy"

    # Recommended action & human explanation
    if risk_status == "critical":
        if expedite_recommended:
            rec_action = f"Expedite {recommended_order_qty} {unit}(s) or source alternate supplier immediately (stockout in {days_until_stockout}d vs {lt}d lead time)."
        else:
            rec_action = f"Place urgent replenishment order for {recommended_order_qty} {unit}(s) today."
    elif risk_status == "low_stock":
        rec_action = f"Schedule purchase order of {recommended_order_qty} {unit}(s) within review window."
    elif risk_status == "slow_moving":
        rec_action = "Pause purchasing; run bundle/markdown promotion to release tied-up working capital."
    elif risk_status == "overstock":
        rec_action = f"Pause reorders; ₹{excess_val:,.0f} estimated excess stock ({excess_units:.0f} {unit}s above target)."
    else:
        rec_action = "Stock level is healthy; monitor during next scheduled review."

    explanation = (
        f"On hand: {current_stock:.0f} {unit}(s) (₹{inv_val:,.0f}). "
        f"Expected demand: {avg_daily_rounded:.2f}/day ({forecast_model}). "
        f"Lead-time demand ({lt}d): {lead_time_demand:.1f}; Safety stock: {safety_stock:.1f}; "
        f"Dynamic ROP: {dynamic_rop:.1f}; Target ({lt}+{rp}d): {target_inv:.1f}."
    )

    return InventoryItem(
        product_id=product_id,
        product_name=product_name,
        category=category,
        unit=unit,
        product_status=status_norm,
        launch_date=launch_date,
        current_stock=round(current_stock, 2),
        reorder_level=round(reorder_level, 2) if reorder_level is not None else None,
        unit_cost=round(unit_cost, 2),
        supplier_lead_time=lt,
        snapshot_date=snapshot_date,
        snapshot_stale=snapshot_stale,
        snapshot_warning=snapshot_warning,
        inventory_value=inv_val,
        forecast_daily_demand=avg_daily_rounded,
        seven_day_demand=seven_day_demand,
        forecast_model=forecast_model,
        forecast_reliability=forecast_reliability,
        lead_time_demand=lead_time_demand,
        safety_stock=safety_stock,
        safety_stock_method=ss_method,
        dynamic_reorder_point=dynamic_rop,
        target_inventory=target_inv,
        stock_coverage_days=stock_coverage_days,
        stock_coverage_note=coverage_note,
        projected_stockout_date=projected_stockout_date,
        days_until_stockout=days_until_stockout,
        shortage_before_arrival_units=shortage_before_arrival,
        expedite_recommended=expedite_recommended,
        recommended_order_qty=recommended_order_qty,
        estimated_order_cost=estimated_order_cost,
        excess_stock_units=excess_units,
        excess_stock_value=excess_val,
        risk_status=risk_status,
        warnings=warnings,
        recommended_action=rec_action,
        explanation=explanation,
        avg_selling_price=avg_selling_price,
        estimated_unit_margin=est_unit_margin,
        sales_last_30_days=sales_last_30_days,
        days_since_last_sale=days_since_last_sale,
    )


def evaluate_all_inventory(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    review_period_days: Optional[int] = None,
    safety_buffer_days: Optional[int] = None,
    fixed_safety_stock: Optional[float] = None,
    demand_multiplier: float = 1.0,
    supplier_delay_days: int = 0,
    forecast_cache: Optional[dict[str, tuple[Any, list[float]]]] = None,
) -> tuple[list[InventoryItem], dict[str, tuple[Any, list[float]]]]:
    if products_df.empty:
        return [], {}

    rp = review_period_days if review_period_days is not None else settings.REVIEW_PERIOD_DAYS
    inv_map = inventory_df.set_index("product_id").to_dict("index") if not inventory_df.empty else {}

    # Reference date is latest date across sales or inventory snapshots
    ref_candidates: list[str] = []
    if not sales_df.empty:
        ref_candidates.append(str(sales_df["date"].max()))
    if not inventory_df.empty:
        ref_candidates.append(str(inventory_df["snapshot_date"].max()))
    ref_date = date.fromisoformat(max(ref_candidates)) if ref_candidates else date.today()
    global_end_str = str(sales_df["date"].max()) if not sales_df.empty else ref_date.isoformat()

    cache = forecast_cache if forecast_cache is not None else {}
    items: list[InventoryItem] = []

    # Pre-aggregate sales stats per product
    sales_by_pid = {pid: grp for pid, grp in sales_df.groupby("product_id")} if not sales_df.empty else {}
    last_30_cutoff = (ref_date - timedelta(days=29)).isoformat()

    for _, prow in products_df.iterrows():
        pid = str(prow["product_id"])
        inv = inv_map.get(pid)
        base_lt = int(inv["supplier_lead_time"]) if inv and inv.get("supplier_lead_time") is not None else None
        eff_lt = (base_lt + max(0, supplier_delay_days)) if base_lt is not None else None
        min_internal = max(30, (eff_lt or 7) + rp + 7)

        if pid in cache:
            f_resp, f_vec = cache[pid]
        else:
            dates, values = build_product_daily_series(
                product_id=pid,
                sales_df=sales_df,
                global_end_date=global_end_str,
                launch_date=prow.get("launch_date"),
            )
            f_resp, f_vec = forecast_product_series(
                product_id=pid,
                product_name=str(prow["product_name"]),
                category=str(prow["category"]),
                status=str(prow["status"]),
                dates=dates,
                values=values,
                horizon=15,
                min_internal_days=min_internal,
            )
            cache[pid] = (f_resp, f_vec)

        scaled_vec = [max(0.0, float(v) * demand_multiplier) for v in f_vec]
        scaled_mae = (f_resp.mae * demand_multiplier) if f_resp.mae is not None else None

        p_sales = sales_by_pid.get(pid)
        if p_sales is not None and not p_sales.empty:
            tot_val = float(p_sales["sales_value"].sum())
            tot_qty = float(p_sales["quantity"].sum())
            avg_price = round(tot_val / tot_qty, 2) if tot_qty > 0 else None
            recent_30 = int(round(p_sales[p_sales["date"] >= last_30_cutoff]["quantity"].sum()))
            last_sale_str = str(p_sales["date"].max())
            days_since = (ref_date - date.fromisoformat(last_sale_str)).days
        else:
            avg_price = None
            recent_30 = 0
            days_since = None

        item = evaluate_product_inventory(
            product_id=pid,
            product_name=str(prow["product_name"]),
            category=str(prow["category"]),
            unit=str(prow["unit"]),
            product_status=str(prow["status"]),
            launch_date=prow.get("launch_date"),
            current_stock=float(inv["current_stock"]) if inv else None,
            reorder_level=float(inv["reorder_level"]) if inv else None,
            unit_cost=float(inv["unit_cost"]) if inv else None,
            supplier_lead_time=eff_lt,
            snapshot_date=str(inv["snapshot_date"]) if inv else None,
            daily_forecast=scaled_vec,
            forecast_model=f_resp.selected_model,
            forecast_reliability=f_resp.reliability,
            forecast_mae=scaled_mae,
            reference_date=ref_date,
            review_period_days=rp,
            safety_buffer_days=safety_buffer_days,
            safety_stock_override=fixed_safety_stock,
            avg_selling_price=avg_price,
            sales_last_30_days=recent_30,
            days_since_last_sale=days_since,
        )
        items.append(item)

    return items, cache
