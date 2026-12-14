import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Boxes,
  CheckCircle2,
  Clock,
  IndianRupee,
  Lock,
  PackageX,
  Search,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, OverviewResponse } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { AquaKpiCard, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/UI";
import { OnboardingUpload } from "../components/OnboardingUpload";
import { DateFilter } from "../components/DateFilter";

export const OverviewPage: React.FC = () => {
  const { status, statusLoading, startDate, endDate, openProductDrawer, workspaceVersion } = useApp();
  const navigate = useNavigate();
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tableSearch, setTableSearch] = useState("");

  const loadData = async () => {
    if (!status?.loaded) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.overview({
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion, startDate, endDate]);

  const filteredAttention = useMemo(() => {
    const rows = data?.attention_table || [];
    const q = tableSearch.trim().toLowerCase();
    if (!q) return rows;
    return rows.filter(
      (r) =>
        r.product_name.toLowerCase().includes(q) ||
        r.product_id.toLowerCase().includes(q) ||
        r.category.toLowerCase().includes(q)
    );
  }, [data, tableSearch]);

  if (statusLoading && !status) return <LoadingSkeleton rows={2} />;
  if (!status?.loaded) return <OnboardingUpload showIntro={true} />;
  if (loading && !data) return <LoadingSkeleton rows={3} />;
  if (error) return <ErrorBanner message={error} onRetry={loadData} />;
  if (!data) return null;

  const { kpis } = data;
  const topAction = data.action_cards[0];
  const healthyCount =
    data.inventory_health_distribution.find((d) => d.key === "healthy")?.count ?? 0;

  return (
    <div className="space-y-5">
      {/* Contextual Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs font-medium text-[#627D98]">
          {kpis.total_products} products analyzed · {formatNumber(kpis.total_units_sold)} units sold
        </p>
        <DateFilter />
      </div>

      {/* First Row — Clean White-Mixture KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-12">
        <div className="xl:col-span-3">
          <AquaKpiCard
            variant="ocean"
            label="Total Revenue"
            value={formatINR(kpis.total_revenue)}
            delta={kpis.revenue_growth_pct}
            detail="vs previous period"
            icon={<IndianRupee className="h-4 w-4" />}
            to="/analytics"
            actionLabel="Sales"
          />
        </div>

        <div className="xl:col-span-3">
          <AquaKpiCard
            variant="frosted"
            label="Inventory Value"
            value={formatINR(kpis.current_inventory_value)}
            detail={`${kpis.active_products} active SKUs`}
            icon={<Boxes className="h-4 w-4" />}
            to="/inventory"
            actionLabel="Inventory"
          />
        </div>

        <div className="xl:col-span-3">
          <AquaKpiCard
            variant="medium"
            label="Products at Risk"
            value={String(kpis.products_at_stockout_risk)}
            detail={`${kpis.critical_stockout_count} critical · ${kpis.low_stock_count} low stock`}
            badge={kpis.critical_stockout_count > 0 ? `${kpis.critical_stockout_count} Critical` : undefined}
            icon={<AlertTriangle className="h-4 w-4" />}
            to="/inventory?tab=critical"
            actionLabel="Inspect"
          />
        </div>

        <div className="xl:col-span-3">
          <AquaKpiCard
            variant="aqua"
            label="Money Blocked in Stock"
            value={formatINR(kpis.estimated_excess_inventory_value)}
            detail={`${kpis.overstock_count} overstock · ${kpis.slow_moving_count} slow`}
            icon={<Lock className="h-4 w-4" />}
            to="/inventory?tab=overstock"
            actionLabel="Review"
          />
        </div>
      </div>

      {/* Second Row — Sales Performance (8 cols) + Signature AI Decision Center (4 cols) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <AquaCard variant="frosted" className="p-5 lg:col-span-8 flex flex-col justify-between">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-[#142E48]">Sales Performance</h2>
              <p className="text-xs text-[#627D98]">Daily revenue trajectory (₹)</p>
            </div>
            <Link to="/analytics" className="text-xs font-semibold text-[#1559CE] hover:underline">
              Full sales report →
            </Link>
          </div>
          <div className="mt-4 h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_revenue_trend.map((d) => ({ ...d, label: d.date.slice(5) }))}>
                <defs>
                  <linearGradient id="aquaSalesGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3195EC" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#8CD9F8" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#D3E4F3" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#627D98" }} minTickGap={22} />
                <YAxis tick={{ fontSize: 11, fill: "#627D98" }} tickFormatter={(v) => `₹${Math.round(v / 1000)}k`} />
                <Tooltip
                  contentStyle={{
                    borderRadius: "12px",
                    borderColor: "#D3E4F3",
                    backgroundColor: "#F7FCFF",
                    fontSize: "12px",
                  }}
                  formatter={(val: unknown) => [formatINR(Number(val)), "Revenue"]}
                  labelFormatter={(lbl) => `Date: ${lbl}`}
                />
                <Area
                  type="monotone"
                  dataKey="revenue"
                  stroke="#1559CE"
                  strokeWidth={2.25}
                  fill="url(#aquaSalesGrad)"
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </AquaCard>

        {/* Clean Featured AI Decision Center Card */}
        <AquaCard variant="ocean" className="p-6 lg:col-span-4 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-white/90">
                <Sparkles className="h-3.5 w-3.5" />
                AI Decision Center
              </span>
              <span className="rounded-md bg-white/20 px-2 py-0.5 text-[11px] font-semibold text-white tabular-nums">
                {data.action_cards.length} Urgent
              </span>
            </div>

            {topAction ? (
              <div className="space-y-2.5">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-white/75">
                  Top Priority Recommendation
                </p>
                <h2 className="text-base font-bold leading-snug text-white">{topAction.product_name}</h2>
                <p className="text-xs text-white/90 leading-relaxed">{topAction.problem}</p>

                <div className="rounded-xl bg-white/10 border border-white/20 p-3.5 text-xs space-y-1.5">
                  <p className="text-white/95">
                    <span className="font-semibold">Evidence: </span>
                    {topAction.evidence}
                  </p>
                  <p className="text-white">
                    <span className="font-semibold">Action: </span>
                    {topAction.recommended_action}
                  </p>
                  <p className="text-white/95 tabular-nums">
                    <span className="font-semibold">Est. Cost: </span>
                    {topAction.estimated_cost_label}
                  </p>
                </div>
              </div>
            ) : (
              <p className="text-sm text-white/90">
                All products are currently within healthy operating thresholds.
              </p>
            )}
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-2 pt-2">
            <button
              type="button"
              onClick={() => navigate(topAction ? topAction.action_route : "/purchase-planner")}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-white px-4 py-2 text-xs font-semibold text-[#1D4ED8] hover:bg-[#F8FAFC] transition-colors"
            >
              View Recommendations <ArrowRight className="h-3.5 w-3.5" />
            </button>
            {topAction && (
              <button
                type="button"
                onClick={() => openProductDrawer(topAction.product_id)}
                className="rounded-lg border border-white/35 bg-white/10 px-3.5 py-2 text-xs font-medium text-white hover:bg-white/20 transition-colors"
              >
                Details
              </button>
            )}
          </div>
        </AquaCard>
      </div>

      {/* Third Row — 4 Compact Inventory Insight Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <AquaCard
          variant="critical"
          interactive={true}
          onClick={() => navigate("/inventory?tab=critical")}
          className="p-4"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#627D98]">Critical Stock</span>
            <PackageX className="h-4 w-4 text-[#D85A59]" />
          </div>
          <p className="mt-2 text-2xl font-bold tabular-nums text-[#142E48]">{kpis.critical_stockout_count}</p>
          <p className="mt-1 text-[11px] text-[#D85A59] font-medium">Depleting before arrival</p>
        </AquaCard>

        <AquaCard
          variant="success"
          interactive={true}
          onClick={() => navigate("/inventory")}
          className="p-4"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#627D98]">Healthy Stock</span>
            <CheckCircle2 className="h-4 w-4 text-[#168C80]" />
          </div>
          <p className="mt-2 text-2xl font-bold tabular-nums text-[#142E48]">{healthyCount}</p>
          <p className="mt-1 text-[11px] text-[#168C80] font-medium">Well-covered demand</p>
        </AquaCard>

        <AquaCard
          variant="warning"
          interactive={true}
          onClick={() => navigate("/inventory?tab=slow_moving")}
          className="p-4"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#627D98]">Slow-Moving Products</span>
            <Clock className="h-4 w-4 text-[#D99A3D]" />
          </div>
          <p className="mt-2 text-2xl font-bold tabular-nums text-[#142E48]">{kpis.slow_moving_count}</p>
          <p className="mt-1 text-[11px] text-[#B87D22] font-medium">Low recent velocity</p>
        </AquaCard>

        <AquaCard
          variant="frosted"
          interactive={true}
          onClick={() => navigate("/inventory?tab=overstock")}
          className="p-4 border-t-4 border-t-[#3195EC]"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-[#627D98]">Overstocked Products</span>
            <Boxes className="h-4 w-4 text-[#3195EC]" />
          </div>
          <p className="mt-2 text-2xl font-bold tabular-nums text-[#142E48]">{kpis.overstock_count}</p>
          <p className="mt-1 text-[11px] text-[#1559CE] font-medium">Pause reorders</p>
        </AquaCard>
      </div>

      {/* Products Requiring Attention Table */}
      <AquaCard variant="frosted" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D3E4F3] px-5 py-4">
          <div>
            <h2 className="text-sm font-bold text-[#142E48]">Products Requiring Attention</h2>
            <p className="text-xs text-[#627D98]">Click any product row for demand history and reorder details</p>
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#627D98]" />
            <input
              type="text"
              value={tableSearch}
              onChange={(e) => setTableSearch(e.target.value)}
              placeholder="Filter attention list..."
              className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] pl-8 pr-3 py-1.5 text-xs text-[#0F172A] focus:border-[#2563EB] focus:bg-white focus:outline-none"
            />
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-5 py-3">Product</th>
                <th className="px-4 py-3 text-right">Available Stock</th>
                <th className="px-4 py-3 text-right">Expected Demand/Day</th>
                <th className="px-4 py-3">Stockout Risk</th>
                <th className="px-5 py-3 text-right">Recommended Purchase</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {filteredAttention.map((row) => (
                <tr
                  key={row.product_id}
                  onClick={() => openProductDrawer(row.product_id)}
                  className="cursor-pointer hover:bg-[#F8FAFC] transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-semibold text-[#142E48]">{row.product_name}</div>
                    <div className="text-[11px] text-[#627D98]">
                      {row.product_id} · {row.category}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums text-[#142E48]">{row.current_stock ?? "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums text-[#142E48]">
                    {row.forecast_daily_demand.toFixed(2)}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={row.risk_status} />
                  </td>
                  <td className="px-5 py-3 text-right font-bold tabular-nums text-[#1559CE]">
                    {row.recommended_order_qty > 0 ? `${formatNumber(row.recommended_order_qty)} ${row.unit}` : "0"}
                  </td>
                </tr>
              ))}
              {filteredAttention.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-5 py-8 text-center text-xs text-[#627D98]">
                    No products match this search.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </AquaCard>
    </div>
  );
};
