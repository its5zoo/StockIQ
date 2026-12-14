import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, ShoppingBag, Wallet } from "lucide-react";
import { api, PurchasePlanResponse } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/UI";

const PRESETS = [5000, 10000, 25000, 50000, 100000];

export const PurchasePlannerPage: React.FC = () => {
  const { status, openProductDrawer, addToast, workspaceVersion } = useApp();
  const [searchParams] = useSearchParams();
  const highlightId = searchParams.get("highlight");
  const [budget, setBudget] = useState<number>(25000);
  const [category, setCategory] = useState<string>("all");
  const [plan, setPlan] = useState<PurchasePlanResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const runPlan = async (b: number) => {
    if (!status?.loaded) {
      setPlan(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.purchasePlan({
        budget: Math.max(0, b),
        category: category !== "all" ? category : undefined,
      });
      setPlan(res);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to compute purchase plan";
      setError(msg);
      addToast(msg, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runPlan(budget);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion, category]);

  if (!status?.loaded && !loading) return <EmptyState />;
  if (loading && !plan) return <LoadingSkeleton rows={2} />;
  if (error && !plan) return <ErrorBanner message={error} onRetry={() => runPlan(budget)} />;

  return (
    <div className="space-y-5">
      {/* Featured Blue Budget Card (Inspired by reference hero card) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <AquaCard variant="ocean" waves={true} className="p-6 lg:col-span-6 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-[11px] font-semibold text-white">
              <Wallet className="h-3.5 w-3.5" />
              Available Purchasing Budget
            </span>
            {plan && (
              <a
                href={api.exportUrl("purchase_plan", {
                  budget,
                  category: category !== "all" ? category : undefined,
                })}
                className="inline-flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-[11px] font-semibold text-white hover:bg-white/30"
              >
                <Download className="h-3 w-3" /> Export CSV
              </a>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              runPlan(budget);
            }}
            className="mt-4 space-y-4"
          >
            <div className="flex flex-wrap items-center gap-3">
              <div className="flex items-center rounded-2xl border border-white/30 bg-white/15 px-3.5 py-2 backdrop-blur-[2px]">
                <span className="mr-1.5 text-lg font-bold text-white/90">₹</span>
                <input
                  id="budget-input"
                  type="number"
                  min={0}
                  step={500}
                  aria-label="Purchasing Budget (INR)"
                  value={budget}
                  onChange={(e) => setBudget(Math.max(0, Number(e.target.value)))}
                  className="w-36 bg-transparent text-2xl font-bold text-white tabular-nums focus:outline-none"
                />
              </div>

              <select
                aria-label="Category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-full border border-white/30 bg-white/15 px-3.5 py-2 text-xs font-semibold text-white focus:outline-none"
              >
                <option value="all" className="text-[#142E48]">
                  All categories
                </option>
                {(status?.categories || []).map((c) => (
                  <option key={c} value={c} className="text-[#142E48]">
                    {c}
                  </option>
                ))}
              </select>

              <button
                type="submit"
                disabled={loading}
                className="rounded-full bg-white px-4 py-2 text-xs font-bold text-[#1559CE] shadow-sm hover:bg-[#F3FAFF]"
              >
                {loading ? "Calculating..." : "Optimize Plan"}
              </button>
            </div>

            <div className="flex flex-wrap gap-1.5">
              {PRESETS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => {
                    setBudget(p);
                    runPlan(p);
                  }}
                  className={`rounded-full px-3 py-1 text-xs font-semibold tabular-nums transition-colors ${
                    budget === p
                      ? "bg-white text-[#1559CE]"
                      : "bg-white/15 text-white hover:bg-white/25"
                  }`}
                >
                  {formatINR(p)}
                </button>
              ))}
            </div>
          </form>
        </AquaCard>

        {plan && (
          <div className="lg:col-span-6 grid grid-cols-1 gap-4 sm:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3">
            <AquaCard variant="ice" waves={true} className="p-5 flex flex-col justify-between">
              <p className="text-xs font-semibold text-[#627D98]">Required Investment</p>
              <p className="mt-3 text-2xl font-bold tabular-nums text-[#142E48]">
                {formatINR(plan.full_replenishment_cost)}
              </p>
              <p className="mt-2 text-xs text-[#627D98]">{formatNumber(plan.total_required_units)} units total need</p>
            </AquaCard>

            <AquaCard variant="aqua" waves={true} className="p-5 flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-[#627D98]">Recommended Spending</p>
                <ShoppingBag className="h-4 w-4 text-[#1559CE]" />
              </div>
              <p className="mt-3 text-2xl font-bold tabular-nums text-[#1559CE]">
                {formatINR(plan.optimized_purchasing_cost)}
              </p>
              <p className="mt-2 text-xs text-[#168C80] font-semibold">
                {formatNumber(plan.total_allocated_units)} units funded
              </p>
            </AquaCard>

            <AquaCard variant="frosted" className="p-5 flex flex-col justify-between">
              <p className="text-xs font-semibold text-[#627D98]">Remaining Balance</p>
              <p className="mt-3 text-2xl font-bold tabular-nums text-[#142E48]">
                {formatINR(plan.remaining_budget)}
              </p>
              <p className="mt-2 text-xs text-[#B87D22] font-medium">
                {plan.unfunded_cost > 0
                  ? `${formatINR(plan.unfunded_cost)} unfunded`
                  : "100% requirements funded"}
              </p>
            </AquaCard>
          </div>
        )}
      </div>

      {/* Clean Purchasing Table */}
      {plan && (
        <AquaCard variant="frosted" className="overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D3E4F3] px-5 py-4">
            <div>
              <h2 className="text-sm font-bold text-[#142E48]">Recommended Purchases</h2>
              <p className="text-xs text-[#627D98]">
                Prioritized by stockout urgency, lead time, and unit margin. Individual units assumed.
              </p>
            </div>
            {plan.excluded_products.length > 0 && (
              <span className="rounded-full bg-[#DCEFFF] px-3 py-1 text-[11px] font-semibold text-[#1559CE]">
                {plan.excluded_products.length} excluded (discontinued or missing data)
              </span>
            )}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                <tr>
                  <th className="px-4 py-3">Rank</th>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">Risk</th>
                  <th className="px-4 py-3 text-right">Unit Cost</th>
                  <th className="px-4 py-3 text-right">Needed</th>
                  <th className="px-4 py-3 text-right">Units to Purchase</th>
                  <th className="px-4 py-3 text-right">Unfunded</th>
                  <th className="px-4 py-3 text-right">Cost</th>
                  <th className="px-4 py-3">Reason</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F1F5F9]">
                {plan.allocations.map((a) => (
                  <tr
                    key={a.product_id}
                    className={
                      highlightId === a.product_id
                        ? "bg-[#EFF6FF]"
                        : "hover:bg-[#F8FAFC] transition-colors"
                    }
                  >
                    <td className="px-4 py-3 font-bold tabular-nums text-[#627D98]">#{a.priority_rank}</td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => openProductDrawer(a.product_id)}
                        className="font-semibold text-[#142E48] hover:text-[#1559CE] hover:underline text-left"
                      >
                        {a.product_name}
                      </button>
                      <div className="text-[11px] text-[#627D98]">{a.category}</div>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={a.risk_status} />
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums">{formatINR(a.unit_cost)}</td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#627D98]">{formatNumber(a.required_qty)}</td>
                    <td className="px-4 py-3 text-right font-bold tabular-nums text-[#1559CE]">
                      {formatNumber(a.allocated_qty)}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#627D98]">
                      {formatNumber(a.unfunded_qty)}
                    </td>
                    <td className="px-4 py-3 text-right font-bold tabular-nums text-[#142E48]">
                      {formatINR(a.allocated_cost)}
                    </td>
                    <td className="px-4 py-3 max-w-xs text-[#627D98]">{a.explanation}</td>
                  </tr>
                ))}
                {plan.allocations.length === 0 && (
                  <tr>
                    <td colSpan={9} className="px-4 py-8 text-center text-xs text-[#627D98]">
                      No purchase requirements for the selected filters.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </AquaCard>
      )}
    </div>
  );
};
