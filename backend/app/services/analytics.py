from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional
import numpy as np
import pandas as pd


def _robust_mad_anomalies(
    dates: list[str],
    values: list[float],
    product_id: str,
    product_name: str,
    category: str,
    window: int = 14,
) -> list[dict[str, Any]]:
    """Detect daily sales spikes/drops using rolling median and Median Absolute Deviation (MAD)."""
    if len(values) < 10:
        return []

    s = pd.Series(values, dtype=float)
    rolling_med = s.rolling(window=window, min_periods=5, center=False).median().shift(1)
    anomalies: list[dict[str, Any]] = []

    for i in range(5, len(values)):
        hist_slice = s.iloc[max(0, i - window):i]
        med = rolling_med.iloc[i]
        if pd.isna(med):
            med = float(hist_slice.median())

        mad = float(np.median(np.abs(hist_slice.values - med)))
        obs = float(values[i])

        if mad == 0.0:
            # Handle zero-variance history without division by zero
            if med == 0.0:
                if obs >= 5.0:
                    anomalies.append({
                        "date": dates[i],
                        "product_id": product_id,
                        "product_name": product_name,
                        "category": category,
                        "observed_units": round(obs, 2),
                        "expected_median_units": 0.0,
                        "deviation_pct": None,
                        "robust_score": None,
                        "direction": "spike",
                        "possible_explanation": (
                            "Zero-baseline demand spiked unexpectedly; possible bulk order, promotion, or restock after stockout."
                        ),
                    })
                continue
            else:
                ratio = obs / med
                if ratio >= 2.8 or ratio <= 0.15:
                    direction = "spike" if obs > med else "drop"
                    dev_pct = round(((obs - med) / med) * 100.0, 1)
                    anomalies.append({
                        "date": dates[i],
                        "product_id": product_id,
                        "product_name": product_name,
                        "category": category,
                        "observed_units": round(obs, 2),
                        "expected_median_units": round(float(med), 2),
                        "deviation_pct": dev_pct,
                        "robust_score": None,
                        "direction": direction,
                        "possible_explanation": _anomaly_explanation(direction),
                    })
                continue

        # Standard robust modified Z-score: 0.6745 * (x - med) / MAD
        robust_z = 0.6745 * (obs - med) / mad
        if abs(robust_z) >= 3.5 and abs(obs - med) >= 3.0:
            direction = "spike" if robust_z > 0 else "drop"
            dev_pct = round(((obs - med) / med) * 100.0, 1) if med > 0 else None
            anomalies.append({
                "date": dates[i],
                "product_id": product_id,
                "product_name": product_name,
                "category": category,
                "observed_units": round(obs, 2),
                "expected_median_units": round(float(med), 2),
                "deviation_pct": dev_pct,
                "robust_score": round(float(robust_z), 2),
                "direction": direction,
                "possible_explanation": _anomaly_explanation(direction),
            })

    return anomalies


def _anomaly_explanation(direction: str) -> str:
    if direction == "spike":
        return "Possible bulk B2B purchase, local festival/weekend surge, or promotional discount."
    return "Possible temporary shelf stockout, price resistance, or lower customer footfall."


def compute_sales_analytics(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
    product_id: Optional[str] = None,
) -> dict[str, Any]:
    if products_df.empty or sales_df.empty:
        return {
            "kpis": {
                "total_revenue": 0.0,
                "total_units_sold": 0,
                "avg_daily_sales_value": 0.0,
                "avg_daily_units": 0.0,
                "revenue_growth_pct": None,
                "units_growth_pct": None,
                "estimated_gross_margin_value": None,
                "estimated_gross_margin_pct": None,
                "margin_note": "No sales data available.",
                "active_days": 0,
                "period_days": 0,
            },
            "daily_series": [],
            "category_breakdown": [],
            "weekday_weekend": {"weekday_avg_revenue": 0.0, "weekend_avg_revenue": 0.0, "by_weekday": []},
            "top_products": [],
            "bottom_products": [],
            "product_performance": [],
            "anomalies": [],
            "filters_applied": {
                "start_date": start_date,
                "end_date": end_date,
                "category": category,
                "product_id": product_id,
            },
        }

    # Merge product metadata
    prod_map = products_df.set_index("product_id").to_dict("index")
    inv_cost_map = (
        inventory_df.set_index("product_id")["unit_cost"].to_dict()
        if not inventory_df.empty
        else {}
    )

    sales = sales_df.copy()
    sales["category"] = sales["product_id"].map(lambda p: prod_map.get(p, {}).get("category", "Unknown"))
    sales["product_name"] = sales["product_id"].map(lambda p: prod_map.get(p, {}).get("product_name", p))

    global_min = str(sales["date"].min())
    global_max = str(sales["date"].max())

    eff_start = start_date or global_min
    eff_end = end_date or global_max

    # Filter by category & product first (so preceding period comparison applies same slice)
    sliced = sales
    if category and category.lower() != "all":
        sliced = sliced[sliced["category"] == category]
    if product_id and product_id.lower() != "all":
        sliced = sliced[sliced["product_id"] == product_id]

    cur = sliced[(sliced["date"] >= eff_start) & (sliced["date"] <= eff_end)].copy()

    dt_start = date.fromisoformat(eff_start)
    dt_end = date.fromisoformat(eff_end)
    period_days = max(1, (dt_end - dt_start).days + 1)

    prev_end = dt_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=period_days - 1)
    prev = sliced[(sliced["date"] >= prev_start.isoformat()) & (sliced["date"] <= prev_end.isoformat())]

    total_revenue = float(cur["sales_value"].sum()) if not cur.empty else 0.0
    total_units = int(round(cur["quantity"].sum())) if not cur.empty else 0

    prev_revenue = float(prev["sales_value"].sum()) if not prev.empty else 0.0
    prev_units = float(prev["quantity"].sum()) if not prev.empty else 0.0

    revenue_growth_pct = (
        round(((total_revenue - prev_revenue) / prev_revenue) * 100.0, 2)
        if prev_revenue > 0
        else None
    )
    units_growth_pct = (
        round(((total_units - prev_units) / prev_units) * 100.0, 2)
        if prev_units > 0
        else None
    )

    # Estimated gross margin using CURRENT unit cost only (explicitly not historical net profit)
    est_cost_total = 0.0
    covered_rev = 0.0
    if not cur.empty:
        for pid, grp in cur.groupby("product_id"):
            uc = inv_cost_map.get(pid)
            if uc is not None and uc > 0:
                covered_rev += float(grp["sales_value"].sum())
                est_cost_total += float(grp["quantity"].sum()) * float(uc)

    est_margin_val = round(covered_rev - est_cost_total, 2) if covered_rev > 0 else None
    est_margin_pct = round(((covered_rev - est_cost_total) / covered_rev) * 100.0, 2) if covered_rev > 0 else None

    # Daily continuous date series
    all_dates = [(dt_start + timedelta(days=i)).isoformat() for i in range(period_days)]
    if not cur.empty:
        daily_agg = cur.groupby("date", as_index=False).agg(
            revenue=("sales_value", "sum"),
            units=("quantity", "sum"),
            transactions=("transaction_id", "count"),
        )
        daily_lookup = daily_agg.set_index("date").to_dict("index")
    else:
        daily_lookup = {}

    daily_series = []
    for d in all_dates:
        rec = daily_lookup.get(d, {})
        daily_series.append({
            "date": d,
            "revenue": round(float(rec.get("revenue", 0.0)), 2),
            "units": int(round(float(rec.get("units", 0.0)))),
            "transactions": int(rec.get("transactions", 0)),
        })

    # Category breakdown
    category_breakdown = []
    if not cur.empty:
        cat_agg = cur.groupby("category", as_index=False).agg(
            revenue=("sales_value", "sum"),
            units=("quantity", "sum"),
            transactions=("transaction_id", "count"),
        ).sort_values("revenue", ascending=False)
        for _, row in cat_agg.iterrows():
            rev = float(row["revenue"])
            category_breakdown.append({
                "category": row["category"],
                "revenue": round(rev, 2),
                "units": int(round(row["units"])),
                "transactions": int(row["transactions"]),
                "share_pct": round((rev / total_revenue) * 100.0, 1) if total_revenue > 0 else 0.0,
            })

    # Weekday vs Weekend pattern
    daily_df = pd.DataFrame(daily_series)
    daily_df["dt"] = pd.to_datetime(daily_df["date"])
    daily_df["dow"] = daily_df["dt"].dt.day_of_week
    daily_df["day_name"] = daily_df["dt"].dt.day_name().str[:3]
    daily_df["is_weekend"] = daily_df["dow"].isin([5, 6])

    weekday_rows = daily_df[~daily_df["is_weekend"]]
    weekend_rows = daily_df[daily_df["is_weekend"]]
    weekday_avg_rev = round(float(weekday_rows["revenue"].mean()), 2) if not weekday_rows.empty else 0.0
    weekend_avg_rev = round(float(weekend_rows["revenue"].mean()), 2) if not weekend_rows.empty else 0.0
    weekday_avg_units = round(float(weekday_rows["units"].mean()), 2) if not weekday_rows.empty else 0.0
    weekend_avg_units = round(float(weekend_rows["units"].mean()), 2) if not weekend_rows.empty else 0.0

    day_order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    by_weekday = []
    for idx_d, dname in enumerate(day_order):
        sub = daily_df[daily_df["dow"] == idx_d]
        by_weekday.append({
            "day": dname,
            "avg_revenue": round(float(sub["revenue"].mean()), 2) if not sub.empty else 0.0,
            "avg_units": round(float(sub["units"].mean()), 2) if not sub.empty else 0.0,
        })

    # Product performance (including active products with 0 sales in period if in category/product filter)
    prod_perf: list[dict[str, Any]] = []
    filtered_prods = products_df.copy()
    if category and category.lower() != "all":
        filtered_prods = filtered_prods[filtered_prods["category"] == category]
    if product_id and product_id.lower() != "all":
        filtered_prods = filtered_prods[filtered_prods["product_id"] == product_id]

    cur_by_pid = {pid: grp for pid, grp in cur.groupby("product_id")} if not cur.empty else {}
    prev_by_pid = {pid: grp for pid, grp in prev.groupby("product_id")} if not prev.empty else {}

    for _, prow in filtered_prods.iterrows():
        pid = prow["product_id"]
        cgrp = cur_by_pid.get(pid)
        pgrp = prev_by_pid.get(pid)
        rev = float(cgrp["sales_value"].sum()) if cgrp is not None else 0.0
        units = int(round(cgrp["quantity"].sum())) if cgrp is not None else 0
        avg_price = round(rev / units, 2) if units > 0 else None
        prev_rev_p = float(pgrp["sales_value"].sum()) if pgrp is not None else 0.0
        growth_p = round(((rev - prev_rev_p) / prev_rev_p) * 100.0, 1) if prev_rev_p > 0 else None

        uc = inv_cost_map.get(pid)
        est_gm_val = round(rev - (units * float(uc)), 2) if (uc is not None and units > 0) else None
        est_gm_pct = round(((rev - (units * float(uc))) / rev) * 100.0, 1) if (est_gm_val is not None and rev > 0) else None

        prod_perf.append({
            "product_id": pid,
            "product_name": prow["product_name"],
            "category": prow["category"],
            "status": prow["status"],
            "revenue": round(rev, 2),
            "units_sold": units,
            "avg_daily_units": round(units / period_days, 2),
            "avg_selling_price": avg_price,
            "current_unit_cost": round(float(uc), 2) if uc is not None else None,
            "estimated_gross_margin": est_gm_val,
            "estimated_margin_pct": est_gm_pct,
            "growth_pct": growth_p,
        })

    prod_perf.sort(key=lambda x: x["revenue"], reverse=True)
    top_products = prod_perf[:8]
    bottom_products = sorted(
        [p for p in prod_perf if p["status"] == "active"],
        key=lambda x: (x["revenue"], x["units_sold"]),
    )[:8]

    # Product-level anomaly detection across the selected period
    all_anomalies: list[dict[str, Any]] = []
    if not cur.empty:
        for pid, grp in cur.groupby("product_id"):
            p_meta = prod_map.get(pid, {})
            p_daily = grp.groupby("date")["quantity"].sum().to_dict()
            vals = [float(p_daily.get(d, 0.0)) for d in all_dates]
            anoms = _robust_mad_anomalies(
                dates=all_dates,
                values=vals,
                product_id=pid,
                product_name=p_meta.get("product_name", pid),
                category=p_meta.get("category", "Unknown"),
            )
            all_anomalies.extend(anoms)

    all_anomalies.sort(key=lambda x: (x["date"], abs(x["robust_score"] or 0.0)), reverse=True)

    return {
        "kpis": {
            "total_revenue": round(total_revenue, 2),
            "total_units_sold": total_units,
            "avg_daily_sales_value": round(total_revenue / period_days, 2),
            "avg_daily_units": round(total_units / period_days, 2),
            "revenue_growth_pct": revenue_growth_pct,
            "units_growth_pct": units_growth_pct,
            "estimated_gross_margin_value": est_margin_val,
            "estimated_gross_margin_pct": est_margin_pct,
            "margin_note": "Estimated gross margin using current inventory unit cost; not historical net profit.",
            "active_days": int((daily_df["units"] > 0).sum()),
            "period_days": period_days,
        },
        "daily_series": daily_series,
        "category_breakdown": category_breakdown,
        "weekday_weekend": {
            "weekday_avg_revenue": weekday_avg_rev,
            "weekend_avg_revenue": weekend_avg_rev,
            "weekday_avg_units": weekday_avg_units,
            "weekend_avg_units": weekend_avg_units,
            "by_weekday": by_weekday,
        },
        "top_products": top_products,
        "bottom_products": bottom_products,
        "product_performance": prod_perf,
        "anomalies": all_anomalies[:50],
        "filters_applied": {
            "start_date": eff_start,
            "end_date": eff_end,
            "category": category or "all",
            "product_id": product_id or "all",
            "preceding_start": prev_start.isoformat(),
            "preceding_end": prev_end.isoformat(),
        },
    }
