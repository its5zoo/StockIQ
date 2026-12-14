export interface DatasetFileMeta {
  filename: string;
  file_size_bytes: number;
  total_rows: number;
  accepted_rows: number;
  rejected_rows: number;
  warning_count: number;
  validation_status: "valid" | "valid_with_warnings" | "invalid" | "missing";
  uploaded_at: string;
}

export interface DatasetStatus {
  loaded: boolean;
  is_demo: boolean;
  dataset_label: string;
  loaded_at: string | null;
  date_min: string | null;
  date_max: string | null;
  categories: string[];
  files: Record<string, DatasetFileMeta>;
  counts: Record<string, number>;
}

export interface ValidationIssue {
  file_type: "sales" | "inventory" | "products";
  row_number: number;
  severity: "error" | "warning";
  code: string;
  field?: string;
  message: string;
  raw_value?: string;
}

export interface FileValidationReport {
  file_type: "sales" | "inventory" | "products";
  filename: string;
  file_size_bytes: number;
  total_rows: number;
  accepted_rows: number;
  rejected_rows: number;
  warning_count: number;
  valid: boolean;
  missing_columns: string[];
  issues: ValidationIssue[];
  rejected_records: Record<string, unknown>[];
}

export interface ValidationReport {
  is_valid: boolean;
  is_demo: boolean;
  dataset_label: string;
  loaded_at: string;
  total_rows: number;
  total_accepted: number;
  total_rejected: number;
  total_warnings: number;
  files: Record<string, FileValidationReport>;
  summary_warnings: string[];
}

export interface InventoryItem {
  product_id: string;
  product_name: string;
  category: string;
  unit: string;
  product_status: string;
  launch_date: string | null;
  current_stock: number | null;
  reorder_level: number | null;
  unit_cost: number | null;
  supplier_lead_time: number | null;
  snapshot_date: string | null;
  snapshot_stale: boolean;
  snapshot_warning: string | null;
  inventory_value: number | null;
  forecast_daily_demand: number;
  seven_day_demand: number;
  forecast_model: string;
  forecast_reliability: string;
  lead_time_demand: number;
  safety_stock: number;
  safety_stock_method: string;
  dynamic_reorder_point: number;
  target_inventory: number;
  stock_coverage_days: number | null;
  stock_coverage_note: string;
  projected_stockout_date: string | null;
  days_until_stockout: number | null;
  shortage_before_arrival_units: number;
  expedite_recommended: boolean;
  recommended_order_qty: number;
  estimated_order_cost: number | null;
  excess_stock_units: number;
  excess_stock_value: number;
  risk_status: string;
  warnings: string[];
  recommended_action: string;
  explanation: string;
  avg_selling_price: number | null;
  estimated_unit_margin: number | null;
  sales_last_30_days: number;
  days_since_last_sale: number | null;
}

export interface ActionCard {
  id: string;
  product_id: string;
  product_name: string;
  category: string;
  action_type: string;
  severity: "critical" | "warning" | "info";
  title: string;
  summary: string;
  problem: string;
  evidence: string;
  estimated_cost: number | null;
  estimated_cost_label: string;
  expected_impact: string;
  action_route: string;
  supporting_metrics: Record<string, unknown>;
  recommended_action: string;
}

export interface OverviewResponse {
  kpis: {
    total_revenue: number;
    total_units_sold: number;
    current_inventory_value: number;
    active_products: number;
    total_products: number;
    products_at_stockout_risk: number;
    critical_stockout_count: number;
    low_stock_count: number;
    overstock_count: number;
    slow_moving_count: number;
    insufficient_data_count: number;
    estimated_excess_inventory_value: number;
    revenue_growth_pct: number | null;
  };
  daily_revenue_trend: { date: string; revenue: number; units: number; transactions: number }[];
  category_revenue: { category: string; revenue: number; units: number; share_pct: number }[];
  top_selling_products: {
    product_id: string;
    product_name: string;
    category: string;
    revenue: number;
    units_sold: number;
  }[];
  inventory_health_distribution: { status: string; key: string; count: number }[];
  action_cards: ActionCard[];
  attention_table: InventoryItem[];
  dataset_label: string;
  is_demo: boolean;
}

export interface ForecastResponse {
  product_id: string;
  product_name: string;
  category: string;
  status: string;
  horizon: number;
  selected_model: string;
  total_predicted_units: number;
  avg_daily_demand: number;
  mae: number | null;
  wape: number | null;
  reliability: "high" | "medium" | "low" | "provisional" | "insufficient";
  reliability_reason: string;
  uncertainty_available: boolean;
  reasoning: string[];
  limitations: string[];
  historical: { date: string; units: number }[];
  forecast: {
    date: string;
    predicted_units: number;
    lower_bound: number | null;
    upper_bound: number | null;
  }[];
}

export interface PurchaseAllocation {
  priority_rank: number;
  product_id: string;
  product_name: string;
  category: string;
  risk_status: string;
  current_stock: number;
  forecast_daily_demand: number;
  supplier_lead_time: number;
  days_until_stockout: number | null;
  unit_cost: number;
  estimated_unit_margin: number | null;
  required_qty: number;
  allocated_qty: number;
  unfunded_qty: number;
  allocated_cost: number;
  full_required_cost: number;
  priority_score: number;
  allocation_status: "fully_funded" | "partially_funded" | "unfunded" | "excluded";
  explanation: string;
}

export interface PurchasePlanResponse {
  available_budget: number;
  full_replenishment_cost: number;
  optimized_purchasing_cost: number;
  remaining_budget: number;
  unfunded_cost: number;
  total_required_units: number;
  total_allocated_units: number;
  total_unfunded_units: number;
  products_prioritized_count: number;
  fully_funded_count: number;
  partially_funded_count: number;
  unfunded_count: number;
  excluded_products: { product_id: string; product_name: string; reason: string }[];
  allocations: PurchaseAllocation[];
  assumptions: string[];
  disclaimer: string;
}

export interface SimulateResponse {
  baseline: {
    expected_daily_demand_total: number;
    expected_period_demand_total: number;
    critical_product_count: number;
    low_stock_count: number;
    total_recommended_order_units: number;
    full_replenishment_cost: number;
    allocated_purchasing_cost: number;
    unfunded_cost: number;
    remaining_budget: number;
    avg_stock_coverage_days: number | null;
  };
  simulated: {
    expected_daily_demand_total: number;
    expected_period_demand_total: number;
    critical_product_count: number;
    low_stock_count: number;
    total_recommended_order_units: number;
    full_replenishment_cost: number;
    allocated_purchasing_cost: number;
    unfunded_cost: number;
    remaining_budget: number;
    avg_stock_coverage_days: number | null;
  };
  product_deltas: {
    product_id: string;
    product_name: string;
    category: string;
    current_stock: number | null;
    baseline_daily_demand: number;
    simulated_daily_demand: number;
    baseline_stockout_date: string | null;
    simulated_stockout_date: string | null;
    baseline_order_qty: number;
    simulated_order_qty: number;
    baseline_risk: string;
    simulated_risk: string;
    simulated_allocated_qty: number;
    simulated_allocated_cost: number;
  }[];
  assumptions: string[];
  mutated_original_data: boolean;
}

export interface AdvisorResponse {
  source: "gemini" | "deterministic_fallback";
  model_used: string;
  summary: string;
  supporting_evidence: string[];
  recommended_action: string;
  risks_and_limitations: string[];
  formatted_response: string;
  fallback_reason: string | null;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({ detail: res.statusText }));
    const err = new Error(
      typeof errBody?.detail === "string"
        ? errBody.detail
        : errBody?.detail?.summary_warnings?.[0] || `Request failed (${res.status})`
    ) as Error & { detail?: unknown; status?: number };
    err.detail = errBody?.detail;
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<T>;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      sp.set(k, String(v));
    }
  });
  const q = sp.toString();
  return q ? `?${q}` : "";
}

export const api = {
  health: () => requestJson<{ status: string; dataset_loaded: boolean; is_demo: boolean; gemini_configured: boolean }>("/api/health"),
  datasetStatus: () => requestJson<DatasetStatus>("/api/datasets/status"),
  datasetValidation: () => requestJson<ValidationReport>("/api/datasets/validation"),
  loadDemo: () => requestJson<ValidationReport>("/api/datasets/demo", { method: "POST" }),
  resetWorkspace: () => requestJson<{ reset: boolean; dataset_loaded: boolean }>("/api/datasets/reset", { method: "POST" }),
  uploadDatasets: async (
    files: { sales?: File | null; inventory?: File | null; products?: File | null },
    validateOnly = false
  ): Promise<ValidationReport> => {
    const fd = new FormData();
    if (files.sales) fd.append("sales", files.sales);
    if (files.inventory) fd.append("inventory", files.inventory);
    if (files.products) fd.append("products", files.products);
    fd.append("validate_only", String(validateOnly));
    return requestJson<ValidationReport>("/api/datasets/upload", { method: "POST", body: fd });
  },
  overview: (params: { start_date?: string; end_date?: string; category?: string }) =>
    requestJson<OverviewResponse>(`/api/overview${buildQuery(params)}`),
  analytics: (params: { start_date?: string; end_date?: string; category?: string; product_id?: string }) =>
    requestJson<any>(`/api/analytics${buildQuery(params)}`),
  products: (params: { category?: string; search?: string; status?: string }) =>
    requestJson<{ products: any[]; total: number }>(`/api/products${buildQuery(params)}`),
  productDetail: (productId: string, horizon = 15) =>
    requestJson<any>(`/api/products/${encodeURIComponent(productId)}${buildQuery({ horizon })}`),
  forecast: (productId: string, horizon = 15) =>
    requestJson<ForecastResponse>(`/api/forecast/${encodeURIComponent(productId)}${buildQuery({ horizon })}`),
  inventory: (params: { category?: string; risk_status?: string; search?: string }) =>
    requestJson<{ summary: any; items: InventoryItem[] }>(`/api/inventory${buildQuery(params)}`),
  purchasePlan: (body: {
    budget: number;
    review_period_days?: number;
    safety_buffer_days?: number;
    category?: string;
    include_only_risk?: boolean;
  }) =>
    requestJson<PurchasePlanResponse>("/api/purchase-plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  simulate: (
    body: {
      demand_change_pct: number;
      supplier_delay_days: number;
      budget: number;
      review_period_days: number;
      safety_buffer_days: number;
    },
    signal?: AbortSignal
  ) =>
    requestJson<SimulateResponse>("/api/simulate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    }),
  advisorChat: (body: { question: string; budget?: number; history?: { role: string; content: string }[] }) =>
    requestJson<AdvisorResponse>("/api/advisor/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  exportUrl: (
    reportType: "inventory" | "purchase_plan" | "forecast" | "rejected_records" | "analytics",
    params: Record<string, string | number | undefined> = {}
  ) => `/api/export/${reportType}${buildQuery(params)}`,
  templateUrl: (fileType: "sales" | "inventory" | "products") => `/api/datasets/templates/${fileType}`,
};
