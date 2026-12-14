import React, { useEffect, useState } from "react";
import { ChevronDown, X } from "lucide-react";
import {
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, ForecastResponse, InventoryItem } from "../lib/api";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "./AquaCard";
import { StatusBadge } from "./UI";

export const ProductDetailDrawer: React.FC<{
  productId: string | null;
  onClose: () => void;
}> = ({ productId, onClose }) => {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<{
    product: Record<string, string>;
    inventory: InventoryItem | null;
    forecast: ForecastResponse;
  } | null>(null);

  useEffect(() => {
    if (!productId) {
      setDetail(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    api
      .productDetail(productId, 15)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load product details");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [productId]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && productId) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [productId, onClose]);

  if (!productId) return null;

  const chartData = detail
    ? [
        ...detail.forecast.historical.slice(-45).map((h) => ({
          date: h.date.slice(5),
          actual: h.units,
          forecast: null as number | null,
        })),
        ...detail.forecast.forecast.map((f) => ({
          date: f.date.slice(5),
          actual: null as number | null,
          forecast: f.predicted_units,
        })),
      ]
    : [];

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#142E48]/25 backdrop-blur-[2px]"
      role="dialog"
      aria-modal="true"
    >
      <div className="flex h-full w-full max-w-xl flex-col border-l border-[#D3E4F3] bg-[#F7FCFF] shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#D3E4F3] bg-white px-5 py-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#627D98]">Product Intelligence</p>
            <h2 className="text-base font-bold text-[#142E48]">
              {detail ? detail.product.product_name : productId}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close product details"
            className="rounded-full p-1.5 text-[#627D98] hover:bg-[#E8F2FC] hover:text-[#142E48]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading && <div className="h-56 animate-pulse rounded-2xl bg-[#DCEFFF]" />}
          {error && <div className="rounded-2xl border border-[#F6D3D2] bg-white p-3 text-xs text-[#D85A59]">{error}</div>}

          {detail && !loading && (
            <>
              <div className="flex flex-wrap items-center gap-2.5 text-xs text-[#627D98]">
                <span className="rounded-full bg-white border border-[#D3E4F3] px-2.5 py-0.5 font-mono text-[#142E48]">
                  {detail.product.product_id}
                </span>
                <span>{detail.product.category}</span>
                {detail.inventory && <StatusBadge status={detail.inventory.risk_status} />}
              </div>

              {detail.inventory && (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <AquaCard variant="ice" className="p-3.5">
                    <p className="text-[11px] text-[#627D98]">Available Stock</p>
                    <p className="mt-1 text-base font-bold tabular-nums text-[#142E48]">
                      {detail.inventory.current_stock ?? "—"} {detail.inventory.unit}
                    </p>
                  </AquaCard>
                  <AquaCard variant="frosted" className="p-3.5">
                    <p className="text-[11px] text-[#627D98]">Expected / Day</p>
                    <p className="mt-1 text-base font-bold tabular-nums text-[#142E48]">
                      {detail.inventory.forecast_daily_demand.toFixed(2)}
                    </p>
                  </AquaCard>
                  <AquaCard variant="aqua" className="p-3.5">
                    <p className="text-[11px] text-[#627D98]">Stock Will Last</p>
                    <p className="mt-1 text-base font-bold tabular-nums text-[#142E48]">
                      {detail.inventory.stock_coverage_days !== null
                        ? `${detail.inventory.stock_coverage_days.toFixed(1)}d`
                        : "—"}
                    </p>
                  </AquaCard>
                  <AquaCard variant="ocean" className="p-3.5">
                    <p className="text-[11px] text-white/85">Units to Purchase</p>
                    <p className="mt-1 text-base font-bold tabular-nums text-white">
                      {formatNumber(detail.inventory.recommended_order_qty)}
                    </p>
                  </AquaCard>
                </div>
              )}

              <AquaCard variant="frosted" className="p-4">
                <h3 className="text-xs font-bold text-[#142E48]">Historical vs 15-Day Expected Sales</h3>
                <div className="mt-3 h-52 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#D3E4F3" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#627D98" }} />
                      <YAxis tick={{ fontSize: 11, fill: "#627D98" }} />
                      <Tooltip />
                      <Line
                        type="monotone"
                        dataKey="actual"
                        name="Historical"
                        stroke="#142E48"
                        strokeWidth={1.75}
                        dot={false}
                        isAnimationActive={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="forecast"
                        name="Expected"
                        stroke="#1559CE"
                        strokeWidth={2}
                        strokeDasharray="4 4"
                        dot={false}
                        isAnimationActive={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </AquaCard>

              {detail.inventory && (
                <>
                  <AquaCard variant="ice" waves={true} className="p-4 text-xs">
                    <p className="font-bold text-[#142E48]">Recommended Next Action</p>
                    <p className="mt-1 text-[#142E48] leading-relaxed">{detail.inventory.recommended_action}</p>
                    {detail.inventory.estimated_order_cost !== null && detail.inventory.estimated_order_cost > 0 && (
                      <p className="mt-1.5 font-semibold text-[#1559CE] tabular-nums">
                        Estimated order cost: {formatINR(detail.inventory.estimated_order_cost)}
                      </p>
                    )}
                  </AquaCard>

                  {detail.inventory.warnings.length > 0 && (
                    <AquaCard variant="warning" className="p-4 space-y-1 text-xs">
                      <p className="font-bold text-[#B87D22]">Alerts</p>
                      {detail.inventory.warnings.map((w, idx) => (
                        <p key={idx} className="text-[#142E48]">
                          • {w}
                        </p>
                      ))}
                    </AquaCard>
                  )}

                  <details className="aqua-frosted p-4 group">
                    <summary className="flex cursor-pointer items-center justify-between text-xs font-bold text-[#142E48] list-none">
                      <span>Advanced Details (Model, Safety Stock & Reorder Math)</span>
                      <ChevronDown className="h-4 w-4 text-[#627D98] transition-transform group-open:rotate-180" />
                    </summary>
                    <div className="mt-3 grid grid-cols-2 gap-y-2 border-t border-[#D3E4F3] pt-3 text-xs">
                      <span className="text-[#627D98]">Forecast Model</span>
                      <span className="font-semibold text-[#142E48]">{detail.forecast.selected_model}</span>
                      <span className="text-[#627D98]">7-Day Demand</span>
                      <span className="font-semibold tabular-nums">{detail.inventory.seven_day_demand} units</span>
                      <span className="text-[#627D98]">Lead-Time Demand ({detail.inventory.supplier_lead_time ?? "—"}d)</span>
                      <span className="font-semibold tabular-nums">{detail.inventory.lead_time_demand} units</span>
                      <span className="text-[#627D98]">Safety Stock ({detail.inventory.safety_stock_method})</span>
                      <span className="font-semibold tabular-nums">{detail.inventory.safety_stock} units</span>
                      <span className="text-[#627D98]">Reorder Point</span>
                      <span className="font-semibold tabular-nums">{detail.inventory.dynamic_reorder_point} units</span>
                      <span className="text-[#627D98]">Target Inventory</span>
                      <span className="font-semibold tabular-nums">{detail.inventory.target_inventory} units</span>
                      <span className="text-[#627D98]">Projected Stockout Date</span>
                      <span className="font-semibold tabular-nums">
                        {detail.inventory.projected_stockout_date ?? "None / Withheld"}
                      </span>
                    </div>
                  </details>
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
