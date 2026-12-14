import React, { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Search } from "lucide-react";
import { api, InventoryItem } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/UI";

const TABS = [
  { key: "all", label: "All" },
  { key: "critical", label: "Critical" },
  { key: "low_stock", label: "Low Stock" },
  { key: "overstock", label: "Overstock" },
  { key: "slow_moving", label: "Slow Moving" },
];

type SortField =
  | "current_stock"
  | "forecast_daily_demand"
  | "stock_coverage_days"
  | "recommended_order_qty"
  | "estimated_order_cost";

export const InventoryPage: React.FC = () => {
  const { status, openProductDrawer, workspaceVersion } = useApp();
  const [searchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState(searchParams.get("tab") || "all");
  const [category, setCategory] = useState("all");
  const [search, setSearch] = useState(searchParams.get("q") || "");
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sortField, setSortField] = useState<SortField>("recommended_order_qty");
  const [sortAsc, setSortAsc] = useState(false);
  const [page, setPage] = useState(1);
  const pageSize = 15;

  const loadInventory = async () => {
    if (!status?.loaded) {
      setItems([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.inventory({});
      setItems(res.items);
      setCounts(res.summary.counts || {});
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load inventory");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = searchParams.get("tab");
    if (t) setActiveTab(t);
    const q = searchParams.get("q");
    if (q !== null) setSearch(q);
  }, [searchParams]);

  useEffect(() => {
    loadInventory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return items
      .filter((i) => (activeTab === "all" ? true : i.risk_status === activeTab))
      .filter((i) => (category === "all" ? true : i.category === category))
      .filter((i) => !q || i.product_id.toLowerCase().includes(q) || i.product_name.toLowerCase().includes(q))
      .sort((a, b) => {
        const av = a[sortField] ?? -1;
        const bv = b[sortField] ?? -1;
        return sortAsc ? Number(av) - Number(bv) : Number(bv) - Number(av);
      });
  }, [items, activeTab, category, search, sortField, sortAsc]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);

  const toggleSort = (f: SortField) => {
    if (sortField === f) setSortAsc(!sortAsc);
    else {
      setSortField(f);
      setSortAsc(false);
    }
  };

  if (!status?.loaded && !loading) return <EmptyState />;
  if (loading && items.length === 0) return <LoadingSkeleton rows={2} />;
  if (error) return <ErrorBanner message={error} onRetry={loadInventory} />;

  return (
    <div className="space-y-5">
      {/* Compact Category Overview Cards */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <AquaCard variant="critical" interactive={true} onClick={() => setActiveTab("critical")} className="p-4">
          <p className="text-xs font-semibold text-[#627D98]">Critical Stock</p>
          <p className="mt-1 text-xl font-bold tabular-nums text-[#142E48]">{counts.critical ?? 0}</p>
        </AquaCard>
        <AquaCard variant="warning" interactive={true} onClick={() => setActiveTab("low_stock")} className="p-4">
          <p className="text-xs font-semibold text-[#627D98]">Low Stock</p>
          <p className="mt-1 text-xl font-bold tabular-nums text-[#142E48]">{counts.low_stock ?? 0}</p>
        </AquaCard>
        <AquaCard variant="success" interactive={true} onClick={() => setActiveTab("all")} className="p-4">
          <p className="text-xs font-semibold text-[#627D98]">Healthy Stock</p>
          <p className="mt-1 text-xl font-bold tabular-nums text-[#142E48]">{counts.healthy ?? 0}</p>
        </AquaCard>
        <AquaCard variant="ice" interactive={true} onClick={() => setActiveTab("overstock")} className="p-4">
          <p className="text-xs font-semibold text-[#627D98]">Overstock & Slow</p>
          <p className="mt-1 text-xl font-bold tabular-nums text-[#142E48]">
            {(counts.overstock ?? 0) + (counts.slow_moving ?? 0)}
          </p>
        </AquaCard>
      </div>

      {/* Clean Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {TABS.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => {
                setActiveTab(t.key);
                setPage(1);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                activeTab === t.key
                  ? "bg-[#1D4ED8] text-white"
                  : "border border-[#E2E8F0] bg-white text-[#64748B] hover:text-[#0F172A]"
              }`}
            >
              <span>{t.label}</span>
              <span className={`tabular-nums text-[11px] ${activeTab === t.key ? "text-white/80" : "text-[#94A3B8]"}`}>
                {counts[t.key] ?? 0}
              </span>
            </button>
          ))}
        </div>

        <a
          href={api.exportUrl("inventory", { category: category !== "all" ? category : undefined })}
          className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3.5 py-1.5 text-xs"
        >
          <Download className="h-3.5 w-3.5 text-[#1559CE]" /> Export CSV
        </a>
      </div>

      {/* Table Surface */}
      <AquaCard variant="frosted" className="overflow-hidden">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#D3E4F3] px-5 py-3.5">
          <div className="relative w-full max-w-xs">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[#627D98]" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Search SKU or product..."
              className="w-full rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] pl-8 pr-3 py-1.5 text-xs focus:border-[#2563EB] focus:bg-white focus:outline-none"
            />
          </div>
          <select
            aria-label="Filter category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
            className="rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-medium text-[#0F172A]"
          >
            <option value="all">All categories</option>
            {(status?.categories || []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
              <tr>
                <th className="px-5 py-3">Product</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("current_stock")}>
                  Stock {sortField === "current_stock" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("forecast_daily_demand")}>
                  Expected/Day {sortField === "forecast_daily_demand" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right">Lead Time</th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("stock_coverage_days")}>
                  Stock Will Last {sortField === "stock_coverage_days" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("recommended_order_qty")}>
                  Units to Purchase {sortField === "recommended_order_qty" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-4 py-3 text-right cursor-pointer" onClick={() => toggleSort("estimated_order_cost")}>
                  Order Cost {sortField === "estimated_order_cost" ? (sortAsc ? "↑" : "↓") : ""}
                </th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#F1F5F9]">
              {paged.map((item) => (
                <tr
                  key={item.product_id}
                  onClick={() => openProductDrawer(item.product_id)}
                  className="cursor-pointer hover:bg-[#F8FAFC] transition-colors"
                >
                  <td className="px-5 py-3">
                    <div className="font-semibold text-[#142E48]">{item.product_name}</div>
                    <div className="text-[11px] text-[#627D98] font-mono">{item.product_id}</div>
                  </td>
                  <td className="px-4 py-3 text-[#627D98]">{item.category}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{item.current_stock ?? "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{item.forecast_daily_demand.toFixed(2)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">
                    {item.supplier_lead_time !== null ? `${item.supplier_lead_time}d` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">
                    {item.stock_coverage_days !== null ? `${item.stock_coverage_days.toFixed(1)}d` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right font-bold tabular-nums text-[#1559CE]">
                    {formatNumber(item.recommended_order_qty)}
                  </td>
                  <td className="px-4 py-3 text-right tabular-nums">{formatINR(item.estimated_order_cost)}</td>
                  <td className="px-5 py-3">
                    <StatusBadge status={item.risk_status} />
                  </td>
                </tr>
              ))}
              {paged.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-5 py-8 text-center text-xs text-[#627D98]">
                    No products match the current filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-[#D3E4F3] px-5 py-3 text-xs text-[#627D98]">
          <span>
            {filtered.length === 0
              ? "0 results"
              : `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, filtered.length)} of ${filtered.length}`}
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
