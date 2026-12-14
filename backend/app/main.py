from __future__ import annotations

import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from app.config import settings
from app.models.schemas import (
    ActionCard,
    AdvisorChatRequest,
    AdvisorChatResponse,
    DatasetStatusResponse,
    ForecastResponse,
    InventoryResponse,
    OverviewKPIs,
    PurchasePlanRequest,
    PurchasePlanResponse,
    SimulateRequest,
    SimulateResponse,
    ValidationReportResponse,
)
from app.services.advisor import ask_advisor
from app.services.analytics import compute_sales_analytics
from app.services.exporter import rows_to_csv_bytes
from app.services.forecasting import SUPPORTED_HORIZONS, forecast_product
from app.services.inventory import evaluate_all_inventory
from app.services.optimizer import compute_purchase_plan
from app.services.simulator import run_simulation
from app.services.store import store


@asynccontextmanager
async def lifespan(app: FastAPI):
    restored = store.load_from_persistence()
    if not restored and settings.LOAD_DEMO_ON_STARTUP:
        store.load_demo()
    yield


app = FastAPI(
    title="StockIQ — AI MSME Business Intelligence API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _sanitize_filename(name: Optional[str], fallback: str) -> str:
    base = Path(name or fallback).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or fallback


def _require_loaded():
    if not store.loaded:
        raise HTTPException(
            status_code=400,
            detail="No valid dataset is loaded. Load the demo dataset or upload CSV files first.",
        )


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    mongo_ok = store.mongo.ping() if store.mongo is not None else False
    return {
        "status": "ok",
        "service": "stockiq-backend",
        "dataset_loaded": store.loaded,
        "is_demo": store.is_demo,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "mongodb_connected": mongo_ok,
        "mongodb_db": settings.MONGODB_DB,
    }


@app.post("/api/datasets/demo", response_model=ValidationReportResponse)
def load_demo_dataset() -> ValidationReportResponse:
    return store.load_demo()


@app.post("/api/datasets/reset")
def reset_workspace() -> dict[str, Any]:
    store.reset()
    return {"reset": True, "dataset_loaded": False}


@app.post("/api/datasets/upload", response_model=ValidationReportResponse)
async def upload_datasets(
    sales: Optional[UploadFile] = File(default=None),
    inventory: Optional[UploadFile] = File(default=None),
    products: Optional[UploadFile] = File(default=None),
    validate_only: bool = Form(default=False),
) -> ValidationReportResponse:
    async def _read_checked(up: Optional[UploadFile], key: str, default_name: str) -> tuple[str, bytes]:
        if up is not None:
            fname = _sanitize_filename(up.filename, default_name)
            content = await up.read()
            if len(content) > settings.MAX_UPLOAD_BYTES:
                raise HTTPException(
                    status_code=413,
                    detail=f"{fname} exceeds maximum upload size of {settings.MAX_UPLOAD_MB} MB.",
                )
            return fname, content
        # Reuse existing file bytes if a previous valid dataset is loaded
        if key in store.raw_files:
            return store.raw_files[key]
        raise HTTPException(
            status_code=400,
            detail=f"Missing required CSV file '{key}'. Please upload sales.csv, inventory.csv, and products.csv.",
        )

    p_name, p_bytes = await _read_checked(products, "products", "products.csv")
    s_name, s_bytes = await _read_checked(sales, "sales", "sales.csv")
    i_name, i_bytes = await _read_checked(inventory, "inventory", "inventory.csv")

    report = store.ingest_datasets(
        sales_bytes=s_bytes,
        inventory_bytes=i_bytes,
        products_bytes=p_bytes,
        sales_filename=s_name,
        inventory_filename=i_name,
        products_filename=p_name,
        is_demo=False,
        dataset_label="Custom Uploaded MSME Dataset",
        validate_only=validate_only,
    )
    if not report.is_valid:
        # Preserve previous valid dataset and return 422 with full validation report
        raise HTTPException(status_code=422, detail=report.model_dump())
    return report


@app.get("/api/datasets/status", response_model=DatasetStatusResponse)
def get_dataset_status() -> DatasetStatusResponse:
    return store.get_status()


@app.get("/api/datasets/validation", response_model=ValidationReportResponse)
def get_dataset_validation() -> ValidationReportResponse:
    rep = store.last_validation_attempt or store.validation_report
    if rep is None:
        raise HTTPException(status_code=404, detail="No validation report available yet.")
    return rep


@app.get("/api/datasets/templates/{file_type}")
def download_template(file_type: str) -> Response:
    templates = {
        "products": (
            ["product_id", "product_name", "category", "unit", "launch_date", "status"],
            [["SKU-101", "Sample Whole Wheat Atta 5kg", "Groceries", "bag", "2026-01-15", "active"]],
        ),
        "sales": (
            ["transaction_id", "date", "product_id", "quantity", "selling_price", "sales_value"],
            [["TXN-1001", "2026-12-14", "SKU-101", 4, 245.00, 980.00]],
        ),
        "inventory": (
            ["product_id", "current_stock", "reorder_level", "unit_cost", "supplier_lead_time", "snapshot_date"],
            [["SKU-101", 32, 25, 195.00, 4, "2026-12-14"]],
        ),
    }
    if file_type not in templates:
        raise HTTPException(status_code=404, detail="Template type must be 'products', 'sales', or 'inventory'.")
    headers, rows = templates[file_type]
    csv_bytes = rows_to_csv_bytes(headers, rows)
    return Response(
        content=csv_bytes,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{file_type}_template.csv"'},
    )


@app.get("/api/overview")
def get_overview(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()

    analytics = compute_sales_analytics(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )
    inv_items, _ = evaluate_all_inventory(products_df, sales_df, inventory_df)
    if category and category.lower() != "all":
        filtered_inv = [i for i in inv_items if i.category == category]
    else:
        filtered_inv = inv_items

    inv_val = round(sum(i.inventory_value or 0.0 for i in filtered_inv), 2)
    excess_val = round(sum(i.excess_stock_value for i in filtered_inv), 2)
    crit_count = sum(1 for i in filtered_inv if i.risk_status == "critical")
    low_count = sum(1 for i in filtered_inv if i.risk_status == "low_stock")
    over_count = sum(1 for i in filtered_inv if i.risk_status == "overstock")
    slow_count = sum(1 for i in filtered_inv if i.risk_status == "slow_moving")
    insuff_count = sum(1 for i in filtered_inv if i.risk_status == "insufficient_data")
    active_count = sum(1 for i in filtered_inv if i.product_status == "active")

    kpis = OverviewKPIs(
        total_revenue=analytics["kpis"]["total_revenue"],
        total_units_sold=analytics["kpis"]["total_units_sold"],
        current_inventory_value=inv_val,
        active_products=active_count,
        total_products=len(filtered_inv),
        products_at_stockout_risk=crit_count + low_count,
        critical_stockout_count=crit_count,
        low_stock_count=low_count,
        overstock_count=over_count,
        slow_moving_count=slow_count,
        insufficient_data_count=insuff_count,
        estimated_excess_inventory_value=excess_val,
        revenue_growth_pct=analytics["kpis"]["revenue_growth_pct"],
    )

    # Inventory health distribution
    health_dist = [
        {"status": "Healthy", "key": "healthy", "count": sum(1 for i in filtered_inv if i.risk_status == "healthy")},
        {"status": "Low Stock", "key": "low_stock", "count": low_count},
        {"status": "Critical", "key": "critical", "count": crit_count},
        {"status": "Overstock", "key": "overstock", "count": over_count},
        {"status": "Slow-Moving", "key": "slow_moving", "count": slow_count},
        {"status": "Insufficient Data", "key": "insufficient_data", "count": insuff_count},
    ]

    # Build AI Decision Center action cards from real calculations (5-part structured answers)
    action_cards: list[ActionCard] = []
    # 1. Expedite / Reorder immediately
    urgent = sorted(
        [i for i in filtered_inv if i.risk_status in ("critical", "low_stock")],
        key=lambda x: (0 if x.expedite_recommended else 1, x.days_until_stockout or 999, -x.recommended_order_qty),
    )
    for item in urgent[:4]:
        est_cost = float(item.estimated_order_cost or 0.0)
        cost_label = f"₹{est_cost:,.0f}" if est_cost > 0 else "₹0"
        if item.expedite_recommended:
            problem = (
                f"{item.product_name} will run out in {item.days_until_stockout} day(s) — "
                f"before the {item.supplier_lead_time}-day supplier delivery arrives."
            )
            evidence = (
                f"Stock on hand is {item.current_stock:.0f} {item.unit}(s) vs expected sales of "
                f"{item.forecast_daily_demand:.2f}/day (~{item.shortage_before_arrival_units:.0f} units short before arrival)."
            )
            expected_impact = (
                f"Prevents an estimated {item.shortage_before_arrival_units:.0f}-unit stockout and protects ongoing revenue."
            )
            action_cards.append(ActionCard(
                id=f"act-exp-{item.product_id}",
                product_id=item.product_id,
                product_name=item.product_name,
                category=item.category,
                action_type="expedite_supplier",
                severity="critical",
                title="Urgent: Stockout before normal delivery",
                summary=problem,
                problem=problem,
                evidence=evidence,
                estimated_cost=est_cost,
                estimated_cost_label=cost_label,
                expected_impact=expected_impact,
                action_route=f"/purchase-planner?highlight={item.product_id}",
                supporting_metrics={
                    "current_stock": item.current_stock,
                    "daily_forecast": item.forecast_daily_demand,
                    "days_to_stockout": item.days_until_stockout,
                    "lead_time_days": item.supplier_lead_time,
                    "order_qty": item.recommended_order_qty,
                },
                recommended_action=item.recommended_action,
            ))
        else:
            problem = (
                f"{item.product_name} has fallen below its safe reorder level "
                f"({item.current_stock:.0f} vs {item.dynamic_reorder_point:.0f} reorder point)."
            )
            evidence = (
                f"Stock will last ~{item.stock_coverage_days:.1f} days at {item.forecast_daily_demand:.2f} units/day "
                f"(supplier lead time: {item.supplier_lead_time} days)."
                if item.stock_coverage_days is not None
                else f"Current stock ({item.current_stock:.0f}) is below static/dynamic reorder trigger."
            )
            expected_impact = (
                f"Restores buffer for {item.supplier_lead_time + 7} days of demand and avoids lost sales."
            )
            action_cards.append(ActionCard(
                id=f"act-reo-{item.product_id}",
                product_id=item.product_id,
                product_name=item.product_name,
                category=item.category,
                action_type="reorder_immediately",
                severity="critical" if item.risk_status == "critical" else "warning",
                title="Reorder soon to maintain stock",
                summary=problem,
                problem=problem,
                evidence=evidence,
                estimated_cost=est_cost,
                estimated_cost_label=cost_label,
                expected_impact=expected_impact,
                action_route=f"/purchase-planner?highlight={item.product_id}",
                supporting_metrics={
                    "current_stock": item.current_stock,
                    "dynamic_rop": item.dynamic_reorder_point,
                    "daily_forecast": item.forecast_daily_demand,
                    "order_qty": item.recommended_order_qty,
                    "estimated_cost": item.estimated_order_cost,
                },
                recommended_action=item.recommended_action,
            ))

    # 2. Overstock pause card
    top_over = sorted(
        [i for i in filtered_inv if i.risk_status in ("overstock", "slow_moving") and i.excess_stock_value > 0],
        key=lambda x: x.excess_stock_value,
        reverse=True,
    )
    for item in top_over[:2]:
        cov_txt = f"{item.stock_coverage_days:.0f} days" if item.stock_coverage_days is not None else "extended period"
        problem = f"₹{item.excess_stock_value:,.0f} is blocked in excess stock of {item.product_name}."
        evidence = (
            f"Holding {item.current_stock:.0f} {item.unit}(s) against target stock of {item.target_inventory:.0f} "
            f"(will last ~{cov_txt} at {item.forecast_daily_demand:.2f}/day)."
        )
        expected_impact = f"Frees up to ₹{item.excess_stock_value:,.0f} in working capital for urgent SKUs."
        action_cards.append(ActionCard(
            id=f"act-ovr-{item.product_id}",
            product_id=item.product_id,
            product_name=item.product_name,
            category=item.category,
            action_type="pause_purchases",
            severity="warning",
            title="Pause purchases & free blocked cash",
            summary=problem,
            problem=problem,
            evidence=evidence,
            estimated_cost=0.0,
            estimated_cost_label="₹0 (Pause orders)",
            expected_impact=expected_impact,
            action_route=f"/inventory?tab={item.risk_status}",
            supporting_metrics={
                "current_stock": item.current_stock,
                "target_inventory": item.target_inventory,
                "excess_value": item.excess_stock_value,
                "coverage_days": item.stock_coverage_days,
            },
            recommended_action=item.recommended_action,
        ))

    # 3. Anomaly investigation card
    for anom in analytics["anomalies"][:2]:
        problem = f"Unusual sales {anom['direction']} detected for {anom['product_name']} on {anom['date']}."
        evidence = (
            f"Observed {anom['observed_units']} units vs typical daily median of {anom['expected_median_units']} units."
        )
        expected_impact = "Verifying whether this is a one-off event or trend shift prevents over-ordering or stockouts."
        action_cards.append(ActionCard(
            id=f"act-ano-{anom['product_id']}-{anom['date']}",
            product_id=anom["product_id"],
            product_name=anom["product_name"],
            category=anom["category"],
            action_type="investigate_anomaly",
            severity="info",
            title=f"Review unusual sales {anom['direction']}",
            summary=problem,
            problem=problem,
            evidence=evidence,
            estimated_cost=0.0,
            estimated_cost_label="₹0 (Review)",
            expected_impact=expected_impact,
            action_route="/analytics",
            supporting_metrics={
                "date": anom["date"],
                "observed_units": anom["observed_units"],
                "expected_median": anom["expected_median_units"],
                "direction": anom["direction"],
            },
            recommended_action=anom["possible_explanation"],
        ))

    # 4. Data review card
    data_issues = [i for i in filtered_inv if i.risk_status == "insufficient_data" or i.snapshot_stale]
    for item in data_issues[:1]:
        problem = f"Incomplete or outdated stock data for {item.product_name}."
        evidence = item.snapshot_warning or "Insufficient sales/inventory evidence for automated planning."
        expected_impact = "Prevents blind purchasing decisions based on stale or missing counts."
        action_cards.append(ActionCard(
            id=f"act-dat-{item.product_id}",
            product_id=item.product_id,
            product_name=item.product_name,
            category=item.category,
            action_type="review_data",
            severity="warning",
            title="Verify incomplete product data",
            summary=problem,
            problem=problem,
            evidence=evidence,
            estimated_cost=0.0,
            estimated_cost_label="₹0 (Count check)",
            expected_impact=expected_impact,
            action_route="/data",
            supporting_metrics={
                "snapshot_date": item.snapshot_date,
                "forecast_reliability": item.forecast_reliability,
                "current_stock": item.current_stock,
            },
            recommended_action="Verify physical count and upload updated inventory snapshot.",
        ))

    attention_table = sorted(
        [i for i in filtered_inv if i.risk_status in ("critical", "low_stock", "overstock", "slow_moving", "insufficient_data")],
        key=lambda x: (
            {"critical": 0, "low_stock": 1, "insufficient_data": 2, "slow_moving": 3, "overstock": 4}.get(x.risk_status, 5),
            x.days_until_stockout if x.days_until_stockout is not None else 999,
        ),
    )[:15]

    return {
        "kpis": kpis.model_dump(),
        "daily_revenue_trend": analytics["daily_series"],
        "category_revenue": analytics["category_breakdown"],
        "top_selling_products": analytics["top_products"][:6],
        "inventory_health_distribution": health_dist,
        "action_cards": [c.model_dump() for c in action_cards],
        "attention_table": [i.model_dump() for i in attention_table],
        "dataset_label": store.dataset_label,
        "is_demo": store.is_demo,
    }


@app.get("/api/analytics")
def get_analytics(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    product_id: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()
    return compute_sales_analytics(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        start_date=start_date,
        end_date=end_date,
        category=category,
        product_id=product_id,
    )


@app.get("/api/products")
def list_products(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
) -> dict[str, Any]:
    _require_loaded()
    products_df, _, _ = store.snapshot_data()
    df = products_df.copy()
    if category and category.lower() != "all":
        df = df[df["category"] == category]
    if status and status.lower() != "all":
        df = df[df["status"] == status.lower()]
    if search:
        q = search.strip().lower()
        df = df[
            df["product_id"].str.lower().str.contains(q)
            | df["product_name"].str.lower().str.contains(q)
        ]
    return {"products": df.to_dict("records"), "total": int(len(df))}


@app.get("/api/products/{product_id}")
def get_product_detail(
    product_id: str,
    horizon: int = Query(default=15),
) -> dict[str, Any]:
    _require_loaded()
    if horizon not in SUPPORTED_HORIZONS:
        raise HTTPException(status_code=422, detail="Forecast horizon must be 7, 15, or 30 days.")
    products_df, sales_df, inventory_df = store.snapshot_data()
    if products_df[products_df["product_id"] == product_id].empty:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found.")

    f_resp, _ = forecast_product(product_id, products_df, sales_df, horizon=horizon)
    inv_items, _ = evaluate_all_inventory(products_df, sales_df, inventory_df)
    inv_item = next((i for i in inv_items if i.product_id == product_id), None)
    analytics = compute_sales_analytics(products_df, sales_df, inventory_df, product_id=product_id)

    return {
        "product": products_df[products_df["product_id"] == product_id].iloc[0].to_dict(),
        "inventory": inv_item.model_dump() if inv_item else None,
        "forecast": f_resp.model_dump(),
        "anomalies": analytics["anomalies"],
        "sales_kpis": analytics["kpis"],
    }


@app.get("/api/forecast/{product_id}", response_model=ForecastResponse)
def get_forecast(
    product_id: str,
    horizon: int = Query(default=15),
) -> ForecastResponse:
    _require_loaded()
    if horizon not in SUPPORTED_HORIZONS:
        raise HTTPException(status_code=422, detail="Unsupported forecast horizon. Allowed values: 7, 15, 30.")
    products_df, sales_df, _ = store.snapshot_data()
    if products_df[products_df["product_id"] == product_id].empty:
        raise HTTPException(status_code=404, detail=f"Product '{product_id}' not found.")
    resp, _ = forecast_product(product_id, products_df, sales_df, horizon=horizon)
    return resp


@app.get("/api/inventory", response_model=InventoryResponse)
def get_inventory_health(
    category: Optional[str] = Query(default=None),
    risk_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    review_period_days: Optional[int] = Query(default=None, ge=1, le=60),
    safety_buffer_days: Optional[int] = Query(default=None, ge=0, le=30),
    fixed_safety_stock: Optional[float] = Query(default=None, ge=0.0),
) -> InventoryResponse:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()
    all_items, _ = evaluate_all_inventory(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        review_period_days=review_period_days,
        safety_buffer_days=safety_buffer_days,
        fixed_safety_stock=fixed_safety_stock,
    )

    items = all_items
    if category and category.lower() != "all":
        items = [i for i in items if i.category == category]
    if risk_status and risk_status.lower() != "all":
        items = [i for i in items if i.risk_status == risk_status.lower()]
    if search:
        q = search.strip().lower()
        items = [i for i in items if q in i.product_id.lower() or q in i.product_name.lower()]

    counts = {
        "all": len(all_items),
        "critical": sum(1 for i in all_items if i.risk_status == "critical"),
        "low_stock": sum(1 for i in all_items if i.risk_status == "low_stock"),
        "healthy": sum(1 for i in all_items if i.risk_status == "healthy"),
        "overstock": sum(1 for i in all_items if i.risk_status == "overstock"),
        "slow_moving": sum(1 for i in all_items if i.risk_status == "slow_moving"),
        "insufficient_data": sum(1 for i in all_items if i.risk_status == "insufficient_data"),
        "discontinued": sum(1 for i in all_items if i.risk_status == "discontinued"),
    }
    return InventoryResponse(
        summary={
            "counts": counts,
            "total_inventory_value": round(sum(i.inventory_value or 0.0 for i in all_items), 2),
            "total_excess_value": round(sum(i.excess_stock_value for i in all_items), 2),
            "total_recommended_order_cost": round(sum(i.estimated_order_cost or 0.0 for i in all_items), 2),
        },
        items=items,
    )


@app.post("/api/purchase-plan", response_model=PurchasePlanResponse)
def generate_purchase_plan(req: PurchasePlanRequest) -> PurchasePlanResponse:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()
    items, _ = evaluate_all_inventory(
        products_df=products_df,
        sales_df=sales_df,
        inventory_df=inventory_df,
        review_period_days=req.review_period_days,
        safety_buffer_days=req.safety_buffer_days,
        fixed_safety_stock=req.fixed_safety_stock,
    )
    return compute_purchase_plan(
        inventory_items=items,
        budget=req.budget,
        category=req.category,
        include_only_risk=req.include_only_risk,
    )


@app.post("/api/simulate", response_model=SimulateResponse)
def simulate_scenario(req: SimulateRequest) -> SimulateResponse:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()
    return run_simulation(products_df, sales_df, inventory_df, req, forecast_cache=store._forecast_cache)


@app.post("/api/advisor/chat", response_model=AdvisorChatResponse)
def advisor_chat(req: AdvisorChatRequest) -> AdvisorChatResponse:
    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()
    return ask_advisor(products_df, sales_df, inventory_df, req)


@app.get("/api/export/{report_type}")
def export_report(
    report_type: str,
    budget: float = Query(default=25000.0, ge=0.0),
    product_id: Optional[str] = Query(default=None),
    horizon: int = Query(default=15),
    category: Optional[str] = Query(default=None),
) -> Response:
    if report_type == "rejected_records":
        rep = store.last_validation_attempt or store.validation_report
        if rep is None:
            raise HTTPException(status_code=404, detail="No validation report available.")
        rows = []
        for fkey, frep in rep.files.items():
            for rec in frep.rejected_records:
                rows.append([
                    fkey,
                    rec.get("row_number"),
                    rec.get("reason", ""),
                    str({k: v for k, v in rec.items() if k not in ("file_type", "row_number", "reason")}),
                ])
        csv_bytes = rows_to_csv_bytes(["file_type", "row_number", "rejection_reason", "raw_fields"], rows)
        return Response(
            content=csv_bytes,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="stockiq_rejected_records.csv"'},
        )

    _require_loaded()
    products_df, sales_df, inventory_df = store.snapshot_data()

    if report_type == "inventory":
        items, _ = evaluate_all_inventory(products_df, sales_df, inventory_df)
        if category and category.lower() != "all":
            items = [i for i in items if i.category == category]
        headers = [
            "product_id", "product_name", "category", "product_status", "current_stock",
            "reorder_level", "forecast_daily_demand", "supplier_lead_time", "stock_coverage_days",
            "dynamic_reorder_point", "target_inventory", "recommended_order_qty",
            "estimated_order_cost", "excess_stock_value", "risk_status", "recommended_action",
        ]
        rows = [
            [
                i.product_id, i.product_name, i.category, i.product_status, i.current_stock,
                i.reorder_level, i.forecast_daily_demand, i.supplier_lead_time, i.stock_coverage_days,
                i.dynamic_reorder_point, i.target_inventory, i.recommended_order_qty,
                i.estimated_order_cost, i.excess_stock_value, i.risk_status, i.recommended_action,
            ]
            for i in items
        ]
        return Response(
            content=rows_to_csv_bytes(headers, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="stockiq_inventory_health.csv"'},
        )

    if report_type == "purchase_plan":
        items, _ = evaluate_all_inventory(products_df, sales_df, inventory_df)
        plan = compute_purchase_plan(items, budget=budget, category=category)
        headers = [
            "priority_rank", "product_id", "product_name", "category", "risk_status",
            "current_stock", "forecast_daily_demand", "unit_cost", "required_qty",
            "allocated_qty", "unfunded_qty", "allocated_cost", "allocation_status", "explanation",
        ]
        rows = [
            [
                a.priority_rank, a.product_id, a.product_name, a.category, a.risk_status,
                a.current_stock, a.forecast_daily_demand, a.unit_cost, a.required_qty,
                a.allocated_qty, a.unfunded_qty, a.allocated_cost, a.allocation_status, a.explanation,
            ]
            for a in plan.allocations
        ]
        return Response(
            content=rows_to_csv_bytes(headers, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="stockiq_purchase_plan.csv"'},
        )

    if report_type == "forecast":
        if not product_id:
            raise HTTPException(status_code=400, detail="product_id query parameter is required for forecast export.")
        if horizon not in SUPPORTED_HORIZONS:
            raise HTTPException(status_code=422, detail="Forecast horizon must be 7, 15, or 30.")
        f_resp, _ = forecast_product(product_id, products_df, sales_df, horizon=horizon)
        headers = ["product_id", "product_name", "model", "date", "predicted_units", "lower_bound", "upper_bound"]
        rows = [
            [f_resp.product_id, f_resp.product_name, f_resp.selected_model, p.date, p.predicted_units, p.lower_bound, p.upper_bound]
            for p in f_resp.forecast
        ]
        return Response(
            content=rows_to_csv_bytes(headers, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="stockiq_forecast_{product_id}_{horizon}d.csv"'},
        )

    if report_type == "analytics":
        an = compute_sales_analytics(products_df, sales_df, inventory_df, category=category)
        headers = [
            "product_id", "product_name", "category", "status", "revenue",
            "units_sold", "avg_daily_units", "avg_selling_price", "current_unit_cost",
            "estimated_gross_margin", "estimated_margin_pct", "growth_pct",
        ]
        rows = [
            [
                p["product_id"], p["product_name"], p["category"], p["status"], p["revenue"],
                p["units_sold"], p["avg_daily_units"], p["avg_selling_price"], p["current_unit_cost"],
                p["estimated_gross_margin"], p["estimated_margin_pct"], p["growth_pct"],
            ]
            for p in an["product_performance"]
        ]
        return Response(
            content=rows_to_csv_bytes(headers, rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="stockiq_sales_analytics.csv"'},
        )

    raise HTTPException(status_code=404, detail=f"Unknown export report_type '{report_type}'.")
