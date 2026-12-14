import React from "react";
import { AlertCircle, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import { AquaCard, AquaVariant } from "./AquaCard";
import { riskDotClass, riskLabel, riskTextClass } from "../lib/format";

export const AquaKpiCard: React.FC<{
  variant: AquaVariant;
  label: string;
  value: string;
  detail: string;
  delta?: number | null;
  icon: React.ReactNode;
  to?: string;
  actionLabel?: string;
  badge?: string;
}> = ({ variant, label, value, detail, delta, icon, to, actionLabel, badge }) => {
  const isDark = variant === "ocean";

  return (
    <AquaCard variant={variant} className="p-5 flex flex-col justify-between min-h-[144px]">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <span
            className={`flex h-7 w-7 items-center justify-center rounded-lg ${
              isDark ? "bg-white/15 text-white" : "bg-[#EFF6FF] text-[#1D4ED8]"
            }`}
          >
            {icon}
          </span>
          <span
            className={`text-xs font-medium ${
              isDark ? "text-white/90" : "text-[#64748B]"
            }`}
          >
            {label}
          </span>
        </div>
        {badge && (
          <span
            className={`text-[11px] font-semibold ${
              isDark ? "text-white/95" : "text-[#DC2626]"
            }`}
          >
            {badge}
          </span>
        )}
      </div>

      <div className="mt-4">
        <div className="flex items-baseline gap-2">
          <span className={`text-2xl font-bold tracking-tight tabular-nums ${isDark ? "text-white" : "text-[#0F172A]"}`}>
            {value}
          </span>
          {delta !== undefined && delta !== null && (
            <span
              className={`text-xs font-semibold tabular-nums ${
                isDark
                  ? "text-white/90"
                  : delta >= 0
                  ? "text-[#16A34A]"
                  : "text-[#DC2626]"
              }`}
            >
              {delta >= 0 ? `+${delta.toFixed(1)}%` : `${delta.toFixed(1)}%`}
            </span>
          )}
        </div>

        <div className="mt-2 flex items-center justify-between gap-2">
          <p className={`text-xs truncate ${isDark ? "text-white/80" : "text-[#64748B]"}`}>{detail}</p>
          {to && (
            <Link
              to={to}
              className={`inline-flex items-center gap-0.5 text-xs font-medium shrink-0 hover:underline ${
                isDark ? "text-white" : "text-[#1D4ED8]"
              }`}
            >
              {actionLabel || "Open"} <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>
    </AquaCard>
  );
};

/** Clean minimal inline dot + text status (no bubbly pill borders) */
export const StatusBadge: React.FC<{ status: string }> = ({ status }) => (
  <span className={`inline-flex items-center gap-1.5 text-xs font-medium whitespace-nowrap ${riskTextClass(status)}`}>
    <span className={`h-1.5 w-1.5 rounded-full shrink-0 ${riskDotClass(status)}`} />
    {riskLabel(status)}
  </span>
);

export const LoadingSkeleton: React.FC<{ rows?: number }> = ({ rows = 2 }) => (
  <div className="space-y-4 animate-pulse">
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {[1, 2, 3, 4].map((i) => (
        <div key={i} className="aqua-frosted h-36 p-5 space-y-4">
          <div className="h-4 w-28 rounded bg-slate-200" />
          <div className="h-7 w-36 rounded bg-slate-200" />
          <div className="h-3 w-24 rounded bg-slate-100" />
        </div>
      ))}
    </div>
    {Array.from({ length: rows }).map((_, idx) => (
      <div key={idx} className="aqua-frosted h-56 p-5">
        <div className="h-4 w-44 rounded bg-slate-200" />
        <div className="mt-4 h-36 w-full rounded-lg bg-slate-100" />
      </div>
    ))}
  </div>
);

export const EmptyState: React.FC<{
  title?: string;
  description?: string;
  actionLabel?: string;
  actionTo?: string;
}> = ({
  title = "No business data loaded",
  description = "Upload your Sales, Inventory, and Products CSV files to generate forecasts, stock alerts, and smart purchase plans.",
  actionLabel = "Upload Data",
  actionTo = "/data",
}) => (
  <AquaCard variant="frosted" className="p-12 text-center">
    <h3 className="text-base font-semibold text-[#0F172A]">{title}</h3>
    <p className="mx-auto mt-2 max-w-md text-xs text-[#64748B] leading-relaxed">{description}</p>
    {actionTo && (
      <Link to={actionTo} className="btn-aqua-primary mt-5 inline-flex items-center px-4 py-2">
        {actionLabel}
      </Link>
    )}
  </AquaCard>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="aqua-frosted flex items-center justify-between gap-4 border-red-200 px-4 py-3 text-xs text-[#DC2626]">
    <div className="flex items-center gap-2">
      <AlertCircle className="h-4 w-4 shrink-0" />
      <span>{message}</span>
    </div>
    {onRetry && (
      <button type="button" onClick={onRetry} className="btn-aqua-secondary px-3 py-1 text-xs">
        Retry
      </button>
    )}
  </div>
);
