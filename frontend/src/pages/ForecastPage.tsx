import React, { useEffect, useState } from "react";
import { ChevronDown, Download, TrendingUp } from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, ForecastResponse } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { EmptyState, ErrorBanner, LoadingSkeleton } from "../components/UI";

export const ForecastPage: React.FC = () => {
  const { status, workspaceVersion } = useApp();
  const [category, setCategory] = useState("all");
  const [products, setProducts] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [horizon, setHorizon] = useState<number>(15);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!status?.loaded) {
      setProducts([]);
      setSelectedId("");
      setForecast(null);
      setLoading(false);
      return;
    }
    api.products({ category: category !== "all" ? category : undefined }).then((res) => {
      setProducts(res.products);
      if (res.products.length > 0 && !res.products.some((p) => p.product_id === selectedId)) {
        setSelectedId(res.products[0].product_id);
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion, category]);

  const loadForecast = async (pid: string, h: number) => {
    if (!pid) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.forecast(pid, h);
      setForecast(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load forecast");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedId) loadForecast(selectedId, horizon);
  }, [selectedId, horizon]);

  if (!status?.loaded && !loading) return <EmptyState />;
  if (error) return <ErrorBanner message={error} onRetry={() => loadForecast(selectedId, horizon)} />;

  const chartSeries = forecast
    ? [
        ...forecast.historical.slice(-60).map((h) => ({
          date: h.date.slice(5),
          actual: h.units,
          forecast: null as number | null,
          range: null as [number, number] | null,
        })),
        ...forecast.forecast.map((f) => ({
          date: f.date.slice(5),
          actual: null as number | null,
          forecast: f.predicted_units,
          range:
            f.lower_bound !== null && f.upper_bound !== null
              ? ([f.lower_bound, f.upper_bound] as [number, number])
              : null,
        })),
      ]
    : [];

  return (
    <div className="space-y-5">
      {/* Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filter category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-full border border-[#D3E4F3] bg-[#F7FCFF] px-3.5 py-1.5 text-xs font-medium text-[#142E48]"
          >
            <option value="all">All categories</option>
            {(status?.categories || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Select product"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="max-w-[260px] rounded-full border border-[#D3E4F3] bg-[#F7FCFF] px-3.5 py-1.5 text-xs font-medium text-[#142E48]"
          >
            {products.map((p) => (
              <option key={p.product_id} value={p.product_id}>
                {p.product_id} — {p.product_name}
              </option>
            ))}
          </select>

          <div className="inline-flex rounded-full border border-[#D3E4F3] bg-[#F7FCFF] p-0.5">
            {[7, 15, 30].map((h) => (
              <button
                key={h}
                type="button"
                onClick={() => setHorizon(h)}
                className={`rounded-full px-3.5 py-1 text-xs font-semibold transition-all ${
                  horizon === h ? "bg-[#1559CE] text-white shadow-sm" : "text-[#627D98] hover:text-[#142E48]"
                }`}
              >
                {h} Days
              </button>
            ))}
          </div>
        </div>

        {forecast && (
          <a
            href={api.exportUrl("forecast", { product_id: forecast.product_id, horizon })}
            className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5 text-[#1559CE]" /> Export CSV
          </a>
        )}
      </div>

      {loading && !forecast ? (
        <LoadingSkeleton rows={2} />
      ) : (
        forecast && (
          <>
            {/* Featured Water-Inspired Forecast Card + Supporting Summary */}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
              <AquaCard variant="ocean" waves={true} className="p-6 lg:col-span-5 flex flex-col justify-between">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-[11px] font-semibold text-white">
                    <TrendingUp className="h-3.5 w-3.5" />
                    Expected Sales ({horizon} Days)
                  </span>
                  <span className="rounded-full bg-white/25 px-2.5 py-0.5 text-[11px] font-bold uppercase text-white">
                    {forecast.reliability}
                  </span>
                </div>
                <div className="mt-4">
                  <p className="text-3xl font-bold tracking-tight tabular-nums text-white">
                    {formatNumber(forecast.total_predicted_units, 1)} units
                  </p>
                  <p className="mt-1 text-xs text-white/90">{forecast.product_name}</p>
                </div>
                <p className="mt-4 text-xs font-medium text-white/90 tabular-nums">
                  Expected daily rate: {forecast.avg_daily_demand.toFixed(2)} units/day
                </p>
              </AquaCard>

              <AquaCard variant="frosted" className="p-6 lg:col-span-7 flex flex-col justify-between">
                <div>
                  <h2 className="text-sm font-bold text-[#142E48]">Plain-Language Summary</h2>
                  <p className="mt-2 text-xs text-[#142E48] leading-relaxed">
                    {forecast.reliability === "insufficient"
                      ? "This product does not have enough historical sales to generate a reliable forecast."
                      : `Based on ${forecast.historical.length} days of historical sales, ${forecast.product_name} is projected to sell approximately ${forecast.avg_daily_demand.toFixed(2)} units per day (${formatNumber(forecast.total_predicted_units, 1)} total units over the next ${horizon} days).`}
                  </p>
                </div>
                <div className="mt-4 flex flex-wrap gap-3 text-xs text-[#627D98]">
                  <span>
                    Confidence:{" "}
                    <strong className="uppercase text-[#142E48]">{forecast.reliability}</strong>
                  </span>
                  <span>·</span>
                  <span>
                    {forecast.reliability === "high"
                      ? "Consistent historical demand pattern"
                      : forecast.reliability === "medium"
                      ? "Moderate day-to-day sales variation"
                      : forecast.reliability === "provisional"
                      ? "Limited sales history (early estimate)"
                      : "Insufficient or irregular history"}
                  </span>
                </div>
              </AquaCard>
            </div>

            {/* Large Frosted Chart */}
            <AquaCard variant="frosted" className="p-5">
              <h2 className="text-sm font-bold text-[#142E48]">Historical vs Predicted Sales</h2>
              <p className="text-xs text-[#627D98]">
                Solid line = past sales · Dashed blue line = predicted demand
                {forecast.uncertainty_available ? " · Shaded aqua band = expected range" : ""}
              </p>
              <div className="mt-4 h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={chartSeries}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#D3E4F3" vertical={false} />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#627D98" }} minTickGap={18} />
                    <YAxis tick={{ fontSize: 11, fill: "#627D98" }} />
                    <Tooltip />
                    {forecast.uncertainty_available && (
                      <Area
                        type="monotone"
                        dataKey="range"
                        name="Expected Range"
                        stroke="none"
                        fill="#8CD9F8"
                        fillOpacity={0.35}
                        isAnimationActive={false}
                      />
                    )}
                    <Line
                      type="monotone"
                      dataKey="actual"
                      name="Historical Sales"
                      stroke="#142E48"
                      strokeWidth={1.75}
                      dot={false}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="forecast"
                      name="Predicted Sales"
                      stroke="#1559CE"
                      strokeWidth={2.25}
                      strokeDasharray="6 4"
                      dot={{ r: 2 }}
                      isAnimationActive={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </AquaCard>

            {/* Expandable Advanced Details */}
            <details className="aqua-frosted p-5 group">
              <summary className="flex cursor-pointer items-center justify-between text-xs font-bold text-[#142E48] list-none">
                <span>Advanced Details (Model Selection, MAE & WAPE)</span>
                <ChevronDown className="h-4 w-4 text-[#627D98] transition-transform group-open:rotate-180" />
              </summary>
              <div className="mt-4 space-y-4 border-t border-[#D3E4F3] pt-4 text-xs">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-xl bg-[#E8F2FC]/60 p-3">
                    <span className="text-[#627D98]">Selected Model</span>
                    <p className="mt-0.5 font-bold text-[#142E48]">{forecast.selected_model}</p>
                  </div>
                  <div className="rounded-xl bg-[#E8F2FC]/60 p-3">
                    <span className="text-[#627D98]">Backtest MAE</span>
                    <p className="mt-0.5 font-bold tabular-nums text-[#142E48]">
                      {forecast.mae !== null ? `${forecast.mae.toFixed(2)} units/day` : "Unavailable"}
                    </p>
                  </div>
                  <div className="rounded-xl bg-[#E8F2FC]/60 p-3">
                    <span className="text-[#627D98]">Backtest WAPE</span>
                    <p className="mt-0.5 font-bold tabular-nums text-[#142E48]">
                      {forecast.wape !== null ? `${forecast.wape.toFixed(1)}%` : "Unavailable"}
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div>
                    <p className="font-bold text-[#142E48]">Model Reasoning</p>
                    <ul className="mt-1.5 space-y-1 text-[#627D98]">
                      {forecast.reasoning.map((r, idx) => (
                        <li key={idx}>• {r}</li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <p className="font-bold text-[#142E48]">Data Limitations</p>
                    <ul className="mt-1.5 space-y-1 text-[#627D98]">
                      {forecast.limitations.map((l, idx) => (
                        <li key={idx}>• {l}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            </details>
          </>
        )
      )}
    </div>
  );
};
