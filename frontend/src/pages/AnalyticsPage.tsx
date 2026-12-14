import React, { useEffect, useMemo, useState } from "react";
import { BarChart3, Download, IndianRupee, Search, ShoppingBag, TrendingUp } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { AquaKpiCard, EmptyState, ErrorBanner, LoadingSkeleton } from "../components/UI";
import { DateFilter } from "../components/DateFilter";

type SortKey = "revenue" | "units_sold" | "avg_daily_units" | "growth_pct" | "estimated_margin_pct";

export const AnalyticsPage: React.FC = () => {
  const { status, startDate, endDate, openProductDrawer, workspaceVersion } = useApp();
  const [category, setCategory] = useState("all");
  const [productId, setProductId] = useState("all");
  const [productsList, setProductsList] = useState<any[]>([]);
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("revenue");
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 10;

  useEffect(() => {
    if (!status?.loaded) {
      setProductsList([]);
      return;
    }
    api.products({ category: category !== "all" ? category : undefined }).then((r) => setProductsList(r.products));
  }, [status?.loaded, workspaceVersion, category]);

  const loadAnalytics = async () => {
    if (!status?.loaded) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.analytics({
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        category: category !== "all" ? category : undefined,
        product_id: productId !== "all" ? productId : undefined,
      });
      setData(res);
      setPage(1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load sales analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion, startDate, endDate, category, productId]);

  const filteredTable = useMemo(() => {
    const rows: any[] = data?.product_performance || [];
    const q = search.trim().toLowerCase();
    const matched = q
      ? rows.filter(
          (r) =>
            r.product_name.toLowerCase().includes(q) ||
            r.product_id.toLowerCase().includes(q) ||
            r.category.toLowerCase().includes(q)
        )
      : rows;
    return [...matched].sort((a, b) => {
      const av = a[sortKey] ?? -Infinity;
      const bv = b[sortKey] ?? -Infinity;
      return sortAsc ? av - bv : bv - av;
    });
  }, [data, search, sortKey, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filteredTable.length / pageSize));
  const pagedRows = filteredTable.slice((page - 1) * pageSize, page * pageSize);

  const toggleSort = (k: SortKey) => {
    if (sortKey === k) setSortAsc(!sortAsc);
    else {
      setSortKey(k);
      setSortAsc(false);
    }
  };

  if (!status?.loaded && !loading) return <EmptyState />;
  if (loading && !data) return <LoadingSkeleton rows={3} />;
  if (error) return <ErrorBanner message={error} onRetry={loadAnalytics} />;
  if (!data) return null;

  const { kpis } = data;

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <DateFilter />
          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setProductId("all");
            }}
            className="rounded-full border border-[#D3E4F3] bg-[#F7FCFF] px-3.5 py-1.5 text-xs font-medium text-[#142E48] focus:outline-none"
          >
            <option value="all">All categories</option>
            {(status?.categories || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by product"
            value={productId}
            onChange={(e) => setProductId(e.target.value)}
            className="max-w-[230px] rounded-full border border-[#D3E4F3] bg-[#F7FCFF] px-3.5 py-1.5 text-xs font-medium text-[#142E48] focus:outline-none"
          >
            <option value="all">All products</option>
            {productsList.map((p) => (
              <option key={p.product_id} value={p.product_id}>
                {p.product_name}
              </option>
            ))}
          </select>
        </div>

        <a
          href={api.exportUrl("analytics", { category: category !== "all" ? category : undefined })}
          className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
        >
          <Download className="h-3.5 w-3.5 text-[#1559CE]" /> Export CSV
        </a>
      </div>

      {/* Revenue Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <AquaKpiCard
          variant="ocean"
          label="Period Revenue"
          value={formatINR(kpis.total_revenue)}
          delta={kpis.revenue_growth_pct}
          detail={`vs ${data.filters_applied.preceding_start}`}
          icon={<IndianRupee className="h-4 w-4" />}
        />
        <AquaKpiCard
          variant="ice"
          label="Units Sold"
          value={formatNumber(kpis.total_units_sold)}
          delta={kpis.units_growth_pct}
          detail={`${kpis.active_days} active selling days`}
          icon={<ShoppingBag className="h-4 w-4" />}
        />
        <AquaKpiCard
          variant="aqua"
          label="Avg Daily Sales"
          value={formatINR(kpis.avg_daily_sales_value)}
          detail={`${kpis.avg_daily_units.toFixed(1)} units/day`}
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <AquaKpiCard
          variant="frosted"
          label="Est. Gross Margin"
          value={kpis.estimated_gross_margin_pct !== null ? `${kpis.estimated_gross_margin_pct.toFixed(1)}%` : "—"}
          detail={`${formatINR(kpis.estimated_gross_margin_value)} (current unit cost)`}
          icon={<BarChart3 className="h-4 w-4" />}
        />
      </div>

      {/* Full-Width Interactive Sales Chart */}
      <AquaCard variant="frosted" className="p-5">
        <h2 className="text-sm font-bold text-[#142E48]">Sales Trend</h2>
        <p className="text-xs text-[#627D98]">Daily revenue (₹) over selected date range</p>
        <div className="mt-4 h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data.daily_series.map((d: any) => ({ ...d, label: d.date.slice(5) }))}>
              <defs>
                <linearGradient id="salesTrendGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#3195EC" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#8CD9F8" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#D3E4F3" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#627D98" }} minTickGap={20} />
              <YAxis tick={{ fontSize: 11, fill: "#627D98" }} tickFormatter={(v) => `₹${Math.round(v / 1000)}k`} />
              <Tooltip formatter={(val: unknown) => [formatINR(Number(val)), "Revenue"]} />
              <Area
                type="monotone"
                dataKey="revenue"
                stroke="#1559CE"
                strokeWidth={2.25}
                fill="url(#salesTrendGrad)"
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </AquaCard>

      {/* Category Breakdown & Unusual Sales */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <AquaCard variant="frosted" className="p-5">
          <h2 className="text-sm font-bold text-[#142E48]">Category Breakdown</h2>
          <p className="text-xs text-[#627D98]">
            Weekday avg {formatINR(data.weekday_weekend.weekday_avg_revenue)} · Weekend avg{" "}
            {formatINR(data.weekday_weekend.weekend_avg_revenue)}
          </p>
          <div className="mt-4 space-y-3">
            {data.category_breakdown.map((c: any) => (
              <div key={c.category} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-semibold text-[#142E48]">{c.category}</span>
                  <span className="tabular-nums text-[#627D98]">
                    {formatINR(c.revenue)} ({c.share_pct}%)
                  </span>
                </div>
                <div className="h-2.5 w-full rounded-full bg-[#DCEFFF]">
                  <div
                    className="h-2.5 rounded-full"
                    style={{
                      width: `${Math.min(100, c.share_pct)}%`,
                      background: "linear-gradient(90deg, #8CD9F8 0%, #3195EC 50%, #1559CE 100%)",
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </AquaCard>

        <AquaCard variant="frosted" className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-[#D3E4F3] px-5 py-3.5">
            <h2 className="text-sm font-bold text-[#142E48]">Unusual Sales</h2>
            <span className="rounded-full bg-[#DCEFFF] px-2.5 py-0.5 text-[11px] font-semibold text-[#1559CE]">
              {data.anomalies.length} detected
            </span>
          </div>
          {data.anomalies.length === 0 ? (
            <p className="p-5 text-xs text-[#627D98]">No unusual daily sales changes in this period.</p>
          ) : (
            <div className="divide-y divide-[#E8F2FC] max-h-64 overflow-y-auto">
              {data.anomalies.slice(0, 8).map((a: any, idx: number) => (
                <div key={`${a.product_id}-${a.date}-${idx}`} className="flex items-start justify-between gap-3 px-5 py-3 text-xs">
                  <div>
                    <button
                      type="button"
                      onClick={() => openProductDrawer(a.product_id)}
                      className="font-semibold text-[#142E48] hover:text-[#1559CE] hover:underline text-left"
                    >
                      {a.product_name}
                    </button>
                    <span className="text-[#627D98]"> · {a.date}</span>
                    <p className="mt-0.5 text-[#627D98]">{a.possible_explanation}</p>
                  </div>
                  <div className="shrink-0 text-right tabular-nums">
                    <span className={a.direction === "spike" ? "font-bold text-[#168C80]" : "font-bold text-[#D85A59]"}>
                      {a.observed_units}u
                    </span>
                    <span className="block text-[11px] text-[#627D98]">med {a.expected_median_units}u</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </AquaCard>
      </div>

      {/* Minimal Product Performance Table */}
      <AquaCard variant="frosted" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D3E4F3] px-5 py-4">
          <h2 className="text-sm font-bold text-[#142E48]">Product Performance</h2>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#627D98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search products..."
              className="rounded-full border border-[#D3E4F3] bg-white pl-8 pr-3.5 py-1.5 text-xs focus:border-[#3195EC] focus:outline-none"
            />
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-5 py-3">Product</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("revenue")}>
                  Revenue {sortKey === "revenue" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("units_sold")}>
                  Units {sortKey === "units_sold" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("avg_daily_units")}>
                  Avg/Day {sortKey === "avg_daily_units" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("estimated_margin_pct")}>
                  Est. Margin {sortKey === "estimated_margin_pct" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-5 py-3 text-right cursor-pointer" onClick={() => toggleSort("growth_pct")}>
                  Growth {sortKey === "growth_pct" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {pagedRows.map((p) => (
                <tr
                  key={p.product_id}
                  onClick={() => openProductDrawer(p.product_id)}
                  className="cursor-pointer hover:bg-[#DCEFFF]/50 transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-semibold text-[#142E48]">{p.product_name}</div>
                    <div className="text-[11px] text-[#627D98]">{p.product_id}</div>
                  </td>
                  <td className="px-4 py-3 text-[#627D98]">{p.category}</td>
                  <td className="px-4 py-3 text-right font-bold tabular-nums">{formatINR(p.revenue)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatNumber(p.units_sold)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.avg_daily_units.toFixed(2)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">
                    {p.estimated_margin_pct !== null ? `${p.estimated_margin_pct.toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-5 py-3 text-right font-semibold tabular-nums">
                    {p.growth_pct !== null ? (
                      <span className={p.growth_pct >= 0 ? "text-[#168C80]" : "text-[#D85A59]"}>
                        {p.growth_pct >= 0 ? `+${p.growth_pct}%` : `${p.growth_pct}%`}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-[#D3E4F3] px-5 py-3 text-xs text-[#627D98]">
          <span>
            {filteredTable.length === 0
              ? "0 results"
              : `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, filteredTable.length)} of ${filteredTable.length}`}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="btn-aqua-secondary px-3 py-1 text-xs"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="btn-aqua-secondary px-3 py-1 text-xs"
            >
              Next
            </button>
          </div>
        </div>
      </AquaCard>
    </div>
  );
};
