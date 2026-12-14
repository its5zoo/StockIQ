from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class ValidationIssue(BaseModel):
    file_type: Literal["sales", "inventory", "products"]
    row_number: int
    severity: Literal["error", "warning"]
    code: str
    field: Optional[str] = None
    message: str
    raw_value: Optional[str] = None


class FileValidationReport(BaseModel):
    file_type: Literal["sales", "inventory", "products"]
    filename: str
    file_size_bytes: int
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    warning_count: int
    valid: bool
    missing_columns: list[str] = Field(default_factory=list)
    issues: list[ValidationIssue] = Field(default_factory=list)
    rejected_records: list[dict[str, Any]] = Field(default_factory=list)


class ValidationReportResponse(BaseModel):
    is_valid: bool
    is_demo: bool
    dataset_label: str
    loaded_at: str
    total_rows: int
    total_accepted: int
    total_rejected: int
    total_warnings: int
    files: dict[str, FileValidationReport]
    summary_warnings: list[str] = Field(default_factory=list)


class DatasetFileMeta(BaseModel):
    filename: str
    file_size_bytes: int
    total_rows: int
    accepted_rows: int
    rejected_rows: int
    warning_count: int
    validation_status: Literal["valid", "valid_with_warnings", "invalid", "missing"]
    uploaded_at: str


class DatasetStatusResponse(BaseModel):
    loaded: bool
    is_demo: bool
    dataset_label: str
    loaded_at: Optional[str] = None
    date_min: Optional[str] = None
    date_max: Optional[str] = None
    categories: list[str] = Field(default_factory=list)
    files: dict[str, DatasetFileMeta] = Field(default_factory=dict)
    counts: dict[str, int] = Field(default_factory=dict)


class OverviewKPIs(BaseModel):
    total_revenue: float
    total_units_sold: int
    current_inventory_value: float
    active_products: int
    total_products: int
    products_at_stockout_risk: int
    critical_stockout_count: int
    low_stock_count: int
    overstock_count: int
    slow_moving_count: int
    insufficient_data_count: int
    estimated_excess_inventory_value: float
    revenue_growth_pct: Optional[float] = None


class ActionCard(BaseModel):
    id: str
    product_id: str
    product_name: str
    category: str
    action_type: Literal[
        "reorder_immediately",
        "expedite_supplier",
        "pause_purchases",
        "investigate_anomaly",
        "review_data",
    ]
    severity: Literal["critical", "warning", "info"]
    title: str
    summary: str
    problem: str
    evidence: str
    estimated_cost: Optional[float] = None
    estimated_cost_label: str = "₹0"
    expected_impact: str
    action_route: str = "/purchase-planner"
    supporting_metrics: dict[str, Any]
    recommended_action: str


class ForecastPoint(BaseModel):
    date: str
    predicted_units: float
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None


class ForecastResponse(BaseModel):
    product_id: str
    product_name: str
    category: str
    status: str
    horizon: int
    selected_model: str
    total_predicted_units: float
    avg_daily_demand: float
    mae: Optional[float] = None
    wape: Optional[float] = None
    reliability: Literal["high", "medium", "low", "provisional", "insufficient"]
    reliability_reason: str
    uncertainty_available: bool
    reasoning: list[str]
    limitations: list[str]
    historical: list[dict[str, Any]]
    forecast: list[ForecastPoint]


class InventoryItem(BaseModel):
    product_id: str
    product_name: str
    category: str
    unit: str
    product_status: str
    launch_date: Optional[str] = None
    current_stock: Optional[float] = None
    reorder_level: Optional[float] = None
    unit_cost: Optional[float] = None
    supplier_lead_time: Optional[int] = None
    snapshot_date: Optional[str] = None
    snapshot_stale: bool = False
    snapshot_warning: Optional[str] = None
    inventory_value: Optional[float] = None
    forecast_daily_demand: float
    seven_day_demand: float = 0.0
    forecast_model: str
    forecast_reliability: str
    lead_time_demand: float
    safety_stock: float
    safety_stock_method: str
    dynamic_reorder_point: float
    target_inventory: float
    stock_coverage_days: Optional[float] = None
    stock_coverage_note: str
    projected_stockout_date: Optional[str] = None
    days_until_stockout: Optional[int] = None
    shortage_before_arrival_units: float = 0.0
    expedite_recommended: bool = False
    recommended_order_qty: int
    estimated_order_cost: Optional[float] = None
    excess_stock_units: float = 0.0
    excess_stock_value: float = 0.0
    risk_status: Literal[
        "critical",
        "low_stock",
        "healthy",
        "overstock",
        "slow_moving",
        "insufficient_data",
        "discontinued",
    ]
    warnings: list[str] = Field(default_factory=list)
    recommended_action: str
    explanation: str
    avg_selling_price: Optional[float] = None
    estimated_unit_margin: Optional[float] = None
    sales_last_30_days: int = 0
    days_since_last_sale: Optional[int] = None


class InventoryResponse(BaseModel):
    summary: dict[str, Any]
    items: list[InventoryItem]


class PurchasePlanRequest(BaseModel):
    budget: float = Field(ge=0)
    review_period_days: Optional[int] = Field(default=None, ge=1, le=60)
    safety_buffer_days: Optional[int] = Field(default=None, ge=0, le=30)
    fixed_safety_stock: Optional[float] = Field(default=None, ge=0.0)
    category: Optional[str] = None
    include_only_risk: bool = False


class PurchaseAllocationItem(BaseModel):
    priority_rank: int
    product_id: str
    product_name: str
    category: str
    risk_status: str
    current_stock: float
    forecast_daily_demand: float
    supplier_lead_time: int
    days_until_stockout: Optional[int] = None
    unit_cost: float
    estimated_unit_margin: Optional[float] = None
    required_qty: int
    allocated_qty: int
    unfunded_qty: int
    allocated_cost: float
    full_required_cost: float
    priority_score: float
    allocation_status: Literal["fully_funded", "partially_funded", "unfunded", "excluded"]
    explanation: str


class PurchasePlanResponse(BaseModel):
    available_budget: float
    full_replenishment_cost: float
    optimized_purchasing_cost: float
    remaining_budget: float
    unfunded_cost: float
    total_required_units: int
    total_allocated_units: int
    total_unfunded_units: int
    products_prioritized_count: int
    fully_funded_count: int
    partially_funded_count: int
    unfunded_count: int
    excluded_products: list[dict[str, Any]]
    allocations: list[PurchaseAllocationItem]
    assumptions: list[str]
    disclaimer: str


class SimulateRequest(BaseModel):
    demand_change_pct: float = Field(default=0.0, ge=-80.0, le=300.0)
    supplier_delay_days: int = Field(default=0, ge=0, le=60)
    budget: float = Field(default=50000.0, ge=0.0)
    review_period_days: int = Field(default=7, ge=1, le=60)
    safety_buffer_days: int = Field(default=3, ge=0, le=30)


class SimulateScenarioSummary(BaseModel):
    expected_daily_demand_total: float
    expected_period_demand_total: float
    critical_product_count: int
    low_stock_count: int
    total_recommended_order_units: int
    full_replenishment_cost: float
    allocated_purchasing_cost: float
    unfunded_cost: float
    remaining_budget: float
    avg_stock_coverage_days: Optional[float] = None


class SimulateProductDelta(BaseModel):
    product_id: str
    product_name: str
    category: str
    current_stock: Optional[float] = None
    baseline_daily_demand: float
    simulated_daily_demand: float
    baseline_stockout_date: Optional[str] = None
    simulated_stockout_date: Optional[str] = None
    baseline_order_qty: int
    simulated_order_qty: int
    baseline_risk: str
    simulated_risk: str
    simulated_allocated_qty: int
    simulated_allocated_cost: float


class SimulateResponse(BaseModel):
    baseline: SimulateScenarioSummary
    simulated: SimulateScenarioSummary
    product_deltas: list[SimulateProductDelta]
    assumptions: list[str]
    mutated_original_data: bool = False


class AdvisorChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AdvisorChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    budget: Optional[float] = Field(default=None, ge=0.0)
    history: list[AdvisorChatMessage] = Field(default_factory=list)


class AdvisorChatResponse(BaseModel):
    source: Literal["gemini", "deterministic_fallback"]
    model_used: str
    summary: str
    supporting_evidence: list[str]
    recommended_action: str
    risks_and_limitations: list[str]
    formatted_response: str
    fallback_reason: Optional[str] = None
