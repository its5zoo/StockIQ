from __future__ import annotations

import json
import re
from typing import Any, Optional
import pandas as pd

from app.config import settings
from app.models.schemas import AdvisorChatRequest, AdvisorChatResponse
from app.services.analytics import compute_sales_analytics
from app.services.inventory import evaluate_all_inventory
from app.services.optimizer import compute_purchase_plan
from app.services.simulator import run_simulation
from app.models.schemas import SimulateRequest

SYSTEM_INSTRUCTION = (
    "You are StockIQ, an inventory and business intelligence assistant for small businesses. "
    "Answer using only the supplied business analysis and explicitly identified assumptions. "
    "Never invent sales, costs, stock quantities, profit figures or forecasts. "
    "Distinguish observed facts, predictions and possible explanations. "
    "When information is insufficient, explain what additional data is required. "
    "Provide actionable, understandable recommendations."
)


def _extract_budget_from_question(question: str, explicit_budget: Optional[float]) -> float:
    if explicit_budget is not None:
        return explicit_budget
    # Match ₹10,000 or Rs 10000 or 10000
    m = re.search(r"(?:₹|rs\.?|inr)\s*([0-9][0-9,]*(?:\.[0-9]+)?)", question, re.IGNORECASE)
    if m:
        try:
            return float(m.group(1).replace(",", ""))
        except ValueError:
            pass
    return 15000.0


def _build_structured_context(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    question: str,
    budget: float,
) -> dict[str, Any]:
    analytics = compute_sales_analytics(products_df, sales_df, inventory_df)
    inv_items, _ = evaluate_all_inventory(products_df, sales_df, inventory_df)
    plan = compute_purchase_plan(inv_items, budget=budget)

    critical_items = [i for i in inv_items if i.risk_status == "critical"]
    low_items = [i for i in inv_items if i.risk_status == "low_stock"]
    overstock_items = sorted(
        [i for i in inv_items if i.excess_stock_value > 0 and i.risk_status in ("overstock", "slow_moving")],
        key=lambda x: x.excess_stock_value,
        reverse=True,
    )
    insufficient_items = [i for i in inv_items if i.risk_status == "insufficient_data"]

    # Check if user asks a what-if demand increase/decrease question
    sim_summary = None
    pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", question)
    if ("what if" in question.lower() or "increases by" in question.lower() or "decreases by" in question.lower()) and pct_match:
        pct = float(pct_match.group(1))
        if "decrease" in question.lower() or "drop" in question.lower():
            pct = -pct
        sim_res = run_simulation(
            products_df,
            sales_df,
            inventory_df,
            SimulateRequest(demand_change_pct=pct, budget=budget),
        )
        sim_summary = {
            "demand_change_pct": pct,
            "baseline_critical": sim_res.baseline.critical_product_count,
            "simulated_critical": sim_res.simulated.critical_product_count,
            "baseline_full_cost": sim_res.baseline.full_replenishment_cost,
            "simulated_full_cost": sim_res.simulated.full_replenishment_cost,
            "simulated_allocated_cost": sim_res.simulated.allocated_purchasing_cost,
            "simulated_unfunded_cost": sim_res.simulated.unfunded_cost,
        }

    return {
        "sales_kpis": analytics["kpis"],
        "recent_anomalies": analytics["anomalies"][:5],
        "top_categories": analytics["category_breakdown"][:5],
        "critical_stockouts": [
            {
                "product_id": i.product_id,
                "product_name": i.product_name,
                "current_stock": i.current_stock,
                "forecast_daily_demand": i.forecast_daily_demand,
                "days_until_stockout": i.days_until_stockout,
                "projected_stockout_date": i.projected_stockout_date,
                "lead_time": i.supplier_lead_time,
                "recommended_order_qty": i.recommended_order_qty,
                "estimated_order_cost": i.estimated_order_cost,
                "expedite_recommended": i.expedite_recommended,
            }
            for i in critical_items[:10]
        ],
        "low_stock_count": len(low_items),
        "blocked_overstock": [
            {
                "product_id": i.product_id,
                "product_name": i.product_name,
                "risk_status": i.risk_status,
                "current_stock": i.current_stock,
                "excess_stock_units": i.excess_stock_units,
                "excess_stock_value": i.excess_stock_value,
            }
            for i in overstock_items[:8]
        ],
        "total_excess_value": round(sum(i.excess_stock_value for i in inv_items), 2),
        "total_inventory_value": round(sum(i.inventory_value or 0.0 for i in inv_items), 2),
        "purchase_plan": {
            "budget": plan.available_budget,
            "full_replenishment_cost": plan.full_replenishment_cost,
            "optimized_purchasing_cost": plan.optimized_purchasing_cost,
            "remaining_budget": plan.remaining_budget,
            "unfunded_cost": plan.unfunded_cost,
            "top_allocations": [
                {
                    "rank": a.priority_rank,
                    "product_name": a.product_name,
                    "allocated_qty": a.allocated_qty,
                    "required_qty": a.required_qty,
                    "allocated_cost": a.allocated_cost,
                    "status": a.allocation_status,
                }
                for a in plan.allocations[:8]
            ],
        },
        "simulation_snapshot": sim_summary,
        "insufficient_data_count": len(insufficient_items),
        "assumptions": plan.assumptions,
    }


def _deterministic_answer(question: str, ctx: dict[str, Any]) -> AdvisorChatResponse:
    q = question.lower()
    kpis = ctx["sales_kpis"]
    crits = ctx["critical_stockouts"]
    plan = ctx["purchase_plan"]
    overstock = ctx["blocked_overstock"]
    anomalies = ctx["recent_anomalies"]
    sim = ctx["simulation_snapshot"]

    if sim is not None:
        summary = (
            f"Simulated a {sim['demand_change_pct']:+.0f}% demand shift across active SKUs: "
            f"critical stockout risks change from {sim['baseline_critical']} to {sim['simulated_critical']} product(s), "
            f"and full replenishment demand rises/shifts from ₹{sim['baseline_full_cost']:,.0f} to ₹{sim['simulated_full_cost']:,.0f}."
        )
        evidence = [
            f"Observed baseline critical SKUs: {sim['baseline_critical']} vs simulated: {sim['simulated_critical']}.",
            f"Simulated budget utilization: ₹{sim['simulated_allocated_cost']:,.0f} allocated out of ₹{plan['budget']:,.0f} budget (₹{sim['simulated_unfunded_cost']:,.0f} unfunded).",
        ]
        action = "Pre-order critical fast-movers or increase the purchase budget in the What-if Simulator to cover the demand surge."
        risks = ["Uniform percentage shock is a scenario assumption; actual SKU elasticity may vary.", "Historical sales may omit censored demand during past stockouts."]

    elif any(w in q for w in ("purchase", "buy", "spend", "order", "budget", "₹")):
        top_list = plan["top_allocations"][:5]
        summary = (
            f"With a budget of ₹{plan['budget']:,.0f}, StockIQ prioritizes {len(top_list)} urgent SKUs first, "
            f"allocating ₹{plan['optimized_purchasing_cost']:,.0f} out of ₹{plan['full_replenishment_cost']:,.0f} total replenishment need."
        )
        evidence = [
            f"Top priority: {a['product_name']} — {a['allocated_qty']}/{a['required_qty']} units (₹{a['allocated_cost']:,.0f}, {a['status']})."
            for a in top_list
        ] or ["No SKUs currently require immediate replenishment."]
        if plan["unfunded_cost"] > 0:
            evidence.append(f"Remaining unfunded replenishment requirement: ₹{plan['unfunded_cost']:,.0f}.")
        action = "Approve the prioritized purchase order list on the Purchase Planner page and expedite any SKU stocking out before supplier arrival."
        risks = list(ctx["assumptions"])

    elif any(w in q for w in ("run out", "stockout", "shortage", "next week", "out of stock")):
        next_week = [c for c in crits if c["days_until_stockout"] is not None and c["days_until_stockout"] <= 7]
        target = next_week or crits[:5]
        summary = (
            f"{len(crits)} product(s) are currently at critical stockout risk, including {len(next_week)} projected to run out within 7 days."
            if target
            else "No products are currently projected to hit critical stockout within their lead-time window."
        )
        evidence = [
            f"{c['product_name']}: {c['current_stock']:.0f} on hand vs {c['forecast_daily_demand']:.2f}/day predicted — "
            f"stockout in {c['days_until_stockout']}d ({c['projected_stockout_date'] or 'stale snapshot'}), lead time {c['lead_time']}d."
            for c in target[:5]
        ] or ["All active products with sufficient history currently exceed lead-time demand."]
        action = (
            "Contact suppliers for expedited delivery on items whose projected stockout occurs before normal lead time, and place replenishment orders today."
            if target
            else "Continue routine weekly inventory monitoring."
        )
        risks = ["Stockout projections assume current forecast rates hold and inventory snapshots are up to date."]

    elif any(w in q for w in ("stop purchasing", "stop buying", "pause", "blocked", "overstock", "excess", "slow", "money", "capital")):
        stop_items = [i for i in ctx["blocked_overstock"]]
        if "stop" in q or "pause" in q:
            summary = (
                f"Pause purchasing on {len(stop_items)} overstocked/slow-moving SKU(s) holding ₹{ctx['total_excess_value']:,.0f} in excess stock."
                if stop_items
                else "No overstocked or slow-moving SKUs currently require a purchase freeze."
            )
        else:
            summary = (
                f"Estimated ₹{ctx['total_excess_value']:,.0f} in working capital is tied up above target inventory levels "
                f"(total current inventory value: ₹{ctx['total_inventory_value']:,.0f})."
            )
        evidence = [
            f"{o['product_name']} ({o['risk_status']}): {o['excess_stock_units']:.0f} excess units worth ₹{o['excess_stock_value']:,.0f}."
            for o in overstock[:5]
        ] or ["No major excess inventory pockets detected above target thresholds."]
        action = "Pause automatic reorders for overstocked and discontinued items, and run targeted bundle offers or clearance discounts on slow-moving SKUs."
        risks = ["Excess value is calculated against current target inventory (lead time + review period + safety stock) using current unit cost."]

    elif any(w in q for w in ("decrease", "drop", "spike", "why", "sales", "anomal", "revenue")):
        g = kpis.get("revenue_growth_pct")
        g_txt = f"{g:+.1f}% vs preceding equal period" if g is not None else "no preceding period comparison available"
        summary = (
            f"Observed total revenue is ₹{kpis['total_revenue']:,.0f} across {kpis['total_units_sold']:,} units ({g_txt}). "
            f"Detected {len(anomalies)} recent unusual daily sales shift(s)."
        )
        evidence = [
            f"{a['date']} — {a['product_name']}: observed {a['observed_units']} units vs expected median {a['expected_median_units']} ({a['direction']})."
            for a in anomalies[:4]
        ] or ["No statistically significant MAD anomalies detected in the selected window."]
        action = "Inspect recent drop items for shelf stockouts or price shifts, and review spike items to confirm whether demand was one-off or recurring."
        risks = ["Statistical anomalies indicate unusual deviations, not confirmed root causes; verify store-level events before adjusting orders."]

    else:
        summary = (
            f"Current portfolio overview: ₹{kpis['total_revenue']:,.0f} revenue, ₹{ctx['total_inventory_value']:,.0f} inventory value, "
            f"{len(crits)} critical stockout risk(s), and ₹{ctx['total_excess_value']:,.0f} estimated excess stock."
        )
        evidence = [
            f"Full replenishment requirement is ₹{plan['full_replenishment_cost']:,.0f}; ₹{plan['budget']:,.0f} covers ₹{plan['optimized_purchasing_cost']:,.0f}.",
            f"Products with insufficient demand history: {ctx['insufficient_data_count']}.",
        ]
        if crits:
            evidence.append(f"Most urgent SKU: {crits[0]['product_name']} ({crits[0]['days_until_stockout']}d coverage).")
        action = "Ask specifically about today's purchase priorities, next week's stockout risks, blocked capital, or a demand shock percentage."
        risks = list(ctx["assumptions"])

    formatted = (
        f"**Summary**\n{summary}\n\n"
        f"**Supporting Evidence**\n" + "\n".join(f"- {e}" for e in evidence) + "\n\n"
        f"**Recommended Action**\n{action}\n\n"
        f"**Risks & Limitations**\n" + "\n".join(f"- {r}" for r in risks)
    )
    return AdvisorChatResponse(
        source="deterministic_fallback",
        model_used="StockIQ Deterministic BI Engine",
        summary=summary,
        supporting_evidence=evidence,
        recommended_action=action,
        risks_and_limitations=risks,
        formatted_response=formatted,
    )


def ask_advisor(
    products_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    inventory_df: pd.DataFrame,
    req: AdvisorChatRequest,
) -> AdvisorChatResponse:
    if products_df.empty:
        return AdvisorChatResponse(
            source="deterministic_fallback",
            model_used="StockIQ Deterministic BI Engine",
            summary="No business dataset is currently loaded.",
            supporting_evidence=["Products, sales, and inventory tables are empty."],
            recommended_action="Go to Data Management and load the demo dataset or upload your CSV files.",
            risks_and_limitations=["Analysis requires validated product, sales, and inventory data."],
            formatted_response=(
                "**Summary**\nNo business dataset is currently loaded.\n\n"
                "**Recommended Action**\nLoad the demo dataset or upload CSV files on the Data Management page."
            ),
        )

    budget = _extract_budget_from_question(req.question, req.budget)
    ctx = _build_structured_context(products_df, sales_df, inventory_df, req.question, budget)

    candidate_keys = [k for k in (settings.GEMINI_API_KEY, settings.GEMINI_FALLBACK_API_KEY) if k]
    if not candidate_keys:
        resp = _deterministic_answer(req.question, ctx)
        resp.fallback_reason = "GEMINI_API_KEY is not configured; using deterministic BI engine."
        return resp

    candidate_models = [settings.GEMINI_MODEL]
    if settings.GEMINI_FALLBACK_MODEL and settings.GEMINI_FALLBACK_MODEL not in candidate_models:
        candidate_models.append(settings.GEMINI_FALLBACK_MODEL)

    last_exc: Optional[Exception] = None
    try:
        from google import genai
        from google.genai import types

        prompt_payload = {
            "user_question": req.question,
            "structured_business_analysis": ctx,
            "output_format_instructions": (
                "Respond ONLY as valid JSON with keys: "
                "summary (string), supporting_evidence (array of strings), "
                "recommended_action (string), risks_and_limitations (array of strings)."
            ),
        }
        payload_str = json.dumps(prompt_payload)

        for key_idx, api_key in enumerate(candidate_keys):
            client = genai.Client(api_key=api_key, http_options={"timeout": 15000})
            for model_name in candidate_models:
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=payload_str,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_INSTRUCTION,
                            temperature=0.2,
                            response_mime_type="application/json",
                        ),
                    )
                    parsed = json.loads(response.text or "{}")
                    summary = str(parsed.get("summary") or "").strip()
                    evidence = [str(x) for x in (parsed.get("supporting_evidence") or [])]
                    rec_action = str(parsed.get("recommended_action") or "").strip()
                    risks = [str(x) for x in (parsed.get("risks_and_limitations") or [])]
                    if not summary or not rec_action:
                        raise ValueError("Incomplete JSON response from Gemini")

                    formatted = (
                        f"**Summary**\n{summary}\n\n"
                        f"**Supporting Evidence**\n" + "\n".join(f"- {e}" for e in evidence) + "\n\n"
                        f"**Recommended Action**\n{rec_action}\n\n"
                        f"**Risks & Limitations**\n" + "\n".join(f"- {r}" for r in risks)
                    )
                    fb_note = "Used fallback Gemini key." if key_idx > 0 else None
                    return AdvisorChatResponse(
                        source="gemini",
                        model_used=model_name,
                        summary=summary,
                        supporting_evidence=evidence,
                        recommended_action=rec_action,
                        risks_and_limitations=risks,
                        formatted_response=formatted,
                        fallback_reason=fb_note,
                    )
                except Exception as exc:
                    last_exc = exc
                    continue
    except Exception as exc:
        last_exc = exc

    resp = _deterministic_answer(req.question, ctx)
    resp.fallback_reason = (
        f"Gemini unavailable ({type(last_exc).__name__ if last_exc else 'Error'}); returned deterministic BI analysis."
    )
    return resp
