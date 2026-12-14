import React, { useEffect, useState } from "react";
import { RotateCcw, SlidersHorizontal } from "lucide-react";
import { api, SimulateResponse } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatINR, formatNumber } from "../lib/format";
import { AquaCard } from "../components/AquaCard";
import { EmptyState, ErrorBanner, LoadingSkeleton, StatusBadge } from "../components/UI";

const DEFAULTS = {
  demand_change_pct: 0,
  supplier_delay_days: 0,
  budget: 35000,
  review_period_days: 7,
  safety_buffer_days: 3,
};

export const SimulatorPage: React.FC = () => {
  const { status, openProductDrawer, workspaceVersion } = useApp();
  const [params, setParams] = useState(DEFAULTS);
  const [result, setResult] = useState<SimulateResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const runSim = async (p = params, signal?: AbortSignal) => {
    if (!status?.loaded) {
      setResult(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.simulate(p, signal);
      setResult(res);
    } catch (err: any) {
      if (err?.name === "AbortError") return;
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => {
      runSim(params, controller.signal);
    }, 100);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.loaded, workspaceVersion, params]);

  if (!status?.loaded && !loading) return <EmptyState />;
  if (error && !result) return <ErrorBanner message={error} onRetry={() => runSim(params)} />;

  const b = result?.baseline;
  const s = result?.simulated;

  const critDelta = b && s ? s.critical_product_count - b.critical_product_count : 0;
  const demandDelta = b && s ? s.expected_daily_demand_total - b.expected_daily_demand_total : 0;
  const costDelta = b && s ? s.full_replenishment_cost - b.full_replenishment_cost : 0;

  return (
    <div className="space-y-4">
      <p className="text-xs text-[#64748B]">
        Stress-test festive demand spikes, supplier delays, or budget changes before placing purchase orders.
      </p>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left: Control Panel */}
        <AquaCard variant="frosted" className="p-5 lg:col-span-4 space-y-5 h-fit">
          <div className="flex items-center justify-between border-b border-[#E2E8F0] pb-3">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4 text-[#1D4ED8]" />
              <h2 className="text-sm font-bold text-[#0F172A]">Scenario Controls</h2>
            </div>
            <button
              type="button"
              onClick={() => setParams(DEFAULTS)}
              className="btn-aqua-secondary inline-flex items-center gap-1 px-3 py-1 text-xs"
            >
              <RotateCcw className="h-3 w-3" /> Reset Scenario
            </button>
          </div>

          <div className="space-y-4 text-xs">
            <div>
              <div className="flex justify-between">
                <label htmlFor="sim-demand" className="font-semibold text-[#64748B]">
                  Demand Change
                </label>
                <span className="font-bold tabular-nums text-[#1D4ED8]">
                  {params.demand_change_pct >= 0 ? `+${params.demand_change_pct}%` : `${params.demand_change_pct}%`}
                </span>
              </div>
              <input
                id="sim-demand"
                type="range"
                min={-50}
                max={150}
                step={5}
                value={params.demand_change_pct}
                onChange={(e) => setParams({ ...params, demand_change_pct: Number(e.target.value) })}
                className="mt-2 w-full accent-[#1D4ED8]"
              />
            </div>

            <div>
              <div className="flex justify-between">
                <label htmlFor="sim-delay" className="font-semibold text-[#64748B]">
                  Supplier Delay
                </label>
                <span className="font-bold tabular-nums text-[#1D4ED8]">+{params.supplier_delay_days} days</span>
              </div>
              <input
                id="sim-delay"
                type="range"
                min={0}
                max={21}
                step={1}
                value={params.supplier_delay_days}
                onChange={(e) => setParams({ ...params, supplier_delay_days: Number(e.target.value) })}
                className="mt-2 w-full accent-[#1D4ED8]"
              />
            </div>

            <div>
              <div className="flex justify-between">
                <label htmlFor="sim-review" className="font-semibold text-[#64748B]">
                  Review Period
                </label>
                <span className="font-bold tabular-nums text-[#0F172A]">{params.review_period_days} days</span>
              </div>
              <input
                id="sim-review"
                type="range"
                min={3}
                max={30}
                step={1}
                value={params.review_period_days}
                onChange={(e) => setParams({ ...params, review_period_days: Number(e.target.value) })}
                className="mt-2 w-full accent-[#1D4ED8]"
              />
            </div>

            <div>
              <div className="flex justify-between">
                <label htmlFor="sim-safety" className="font-semibold text-[#64748B]">
                  Safety Stock Buffer
                </label>
                <span className="font-bold tabular-nums text-[#0F172A]">{params.safety_buffer_days} days</span>
              </div>
              <input
                id="sim-safety"
                type="range"
                min={0}
                max={14}
                step={1}
                value={params.safety_buffer_days}
                onChange={(e) => setParams({ ...params, safety_buffer_days: Number(e.target.value) })}
                className="mt-2 w-full accent-[#1D4ED8]"
              />
            </div>

            <div>
              <label htmlFor="sim-budget" className="block font-semibold text-[#64748B]">
                Purchasing Budget (INR)
              </label>
              <div className="mt-1.5 flex items-center rounded-lg border border-[#E2E8F0] bg-white px-3 py-2">
                <span className="mr-1.5 text-[#64748B]">₹</span>
                <input
                  id="sim-budget"
                  type="number"
                  min={0}
                  step={1000}
                  value={params.budget}
                  onChange={(e) => setParams({ ...params, budget: Math.max(0, Number(e.target.value)) })}
                  className="w-full text-sm font-bold text-[#0F172A] tabular-nums focus:outline-none"
                />
              </div>
            </div>
          </div>

          <p className="border-t border-[#E2E8F0] pt-3 text-[11px] text-[#64748B]">
            Read-only simulation. Uploaded business data is never modified.
          </p>
        </AquaCard>

        {/* Right: Baseline vs Simulated Comparison Cards + SKU Table */}
        <div className="lg:col-span-8 space-y-5">
          {error && <ErrorBanner message={error} onRetry={() => runSim(params)} />}
          {loading && !result ? (
            <LoadingSkeleton rows={2} />
          ) : (
            b &&
            s &&
            result && (
              <>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  <AquaCard variant="frosted" className="p-5">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                      Original Baseline
                    </span>
                    <div className="mt-4 grid grid-cols-2 gap-4 text-xs">
                      <div>
                        <p className="text-[#64748B]">Daily Demand</p>
                        <p className="mt-0.5 text-lg font-bold tabular-nums text-[#0F172A]">
                          {formatNumber(b.expected_daily_demand_total, 1)}/d
                        </p>
                      </div>
                      <div>
                        <p className="text-[#64748B]">Critical Risks</p>
                        <p className="mt-0.5 text-lg font-bold tabular-nums text-[#0F172A]">
                          {b.critical_product_count}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#64748B]">Required Spend</p>
                        <p className="mt-0.5 text-base font-bold tabular-nums text-[#0F172A]">
                          {formatINR(b.full_replenishment_cost)}
                        </p>
                      </div>
                      <div>
                        <p className="text-[#64748B]">Unfunded</p>
                        <p className="mt-0.5 text-base font-bold tabular-nums text-[#B45309]">
                          {formatINR(b.unfunded_cost)}
                        </p>
                      </div>
                    </div>
                  </AquaCard>

                  <AquaCard variant="ocean" className={`p-5 transition-opacity ${loading ? "opacity-80" : "opacity-100"}`}>
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-white/90">
                        Simulated Scenario
                      </span>
                      {loading && (
                        <span className="text-[11px] font-medium text-white/80">Updating...</span>
                      )}
                    </div>
                    <div className="mt-4 grid grid-cols-2 gap-4 text-xs">
                      <div>
                        <p className="text-white/80">Daily Demand</p>
                        <p className="mt-0.5 text-lg font-bold tabular-nums text-white">
                          {formatNumber(s.expected_daily_demand_total, 1)}/d
                          {demandDelta !== 0 && (
                            <span className="ml-1.5 text-[11px] font-medium text-white/85">
                              ({demandDelta > 0 ? `+${demandDelta.toFixed(1)}` : demandDelta.toFixed(1)})
                            </span>
                          )}
                        </p>
                      </div>
                      <div>
                        <p className="text-white/80">Critical Risks</p>
                        <p className="mt-0.5 text-lg font-bold tabular-nums text-white">
                          {s.critical_product_count}
                          {critDelta !== 0 && (
                            <span className="ml-1.5 text-[11px] font-medium text-white/85">
                              ({critDelta > 0 ? `+${critDelta}` : critDelta})
                            </span>
                          )}
                        </p>
                      </div>
                      <div>
                        <p className="text-white/80">Required Spend</p>
                        <p className="mt-0.5 text-base font-bold tabular-nums text-white">
                          {formatINR(s.full_replenishment_cost)}
                        </p>
                        {costDelta !== 0 && (
                          <p className="text-[11px] text-white/80 tabular-nums">
                            {costDelta > 0 ? `+${formatINR(costDelta)}` : formatINR(costDelta)}
                          </p>
                        )}
                      </div>
                      <div>
                        <p className="text-white/80">Unfunded</p>
                        <p className="mt-0.5 text-base font-bold tabular-nums text-white">
                          {formatINR(s.unfunded_cost)}
                        </p>
                      </div>
                    </div>
                  </AquaCard>
                </div>

                <AquaCard variant="frosted" className="overflow-hidden">
                  <div className="border-b border-[#E2E8F0] px-5 py-3.5">
                    <h2 className="text-sm font-bold text-[#0F172A]">Product Impact (Top 15 Changes)</h2>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[11px] font-semibold uppercase tracking-wider text-[#64748B]">
                        <tr>
                          <th className="px-5 py-2.5">Product</th>
                          <th className="px-4 py-2.5 text-right">Base/Day</th>
                          <th className="px-4 py-2.5 text-right">Sim/Day</th>
                          <th className="px-4 py-2.5 text-right">Base Order</th>
                          <th className="px-4 py-2.5 text-right">Sim Order</th>
                          <th className="px-5 py-2.5">Sim Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F1F5F9]">
                        {result.product_deltas.slice(0, 15).map((d) => (
                          <tr key={d.product_id} className="hover:bg-[#F8FAFC] transition-colors">
                            <td className="px-5 py-2.5">
                              <button
                                type="button"
                                onClick={() => openProductDrawer(d.product_id)}
                                className="font-semibold text-[#0F172A] hover:text-[#1D4ED8] hover:underline text-left"
                              >
                                {d.product_name}
                              </button>
                            </td>
                            <td className="px-4 py-2.5 text-right tabular-nums">{d.baseline_daily_demand.toFixed(2)}</td>
                            <td className="px-4 py-2.5 text-right font-bold tabular-nums text-[#1D4ED8]">
                              {d.simulated_daily_demand.toFixed(2)}
                            </td>
                            <td className="px-4 py-2.5 text-right tabular-nums">{d.baseline_order_qty}</td>
                            <td className="px-4 py-2.5 text-right font-bold tabular-nums">{d.simulated_order_qty}</td>
                            <td className="px-5 py-2.5">
                              <StatusBadge status={d.simulated_risk} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </AquaCard>
              </>
            )
          )}
        </div>
      </div>
    </div>
  );
};
