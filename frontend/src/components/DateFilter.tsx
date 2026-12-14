import React from "react";
import { DatePreset, useApp } from "../context/AppContext";

export const DateFilter: React.FC = () => {
  const { status, datePreset, setDatePreset, startDate, endDate, setCustomDateRange } = useApp();

  if (!status?.loaded) return null;

  return (
    <div className="inline-flex flex-wrap items-center gap-2 rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs">
      <label htmlFor="page-date-preset" className="font-medium text-[#627D98]">
        Period
      </label>
      <select
        id="page-date-preset"
        value={datePreset}
        onChange={(e) => setDatePreset(e.target.value as DatePreset)}
        className="bg-transparent font-semibold text-[#142E48] focus:outline-none"
      >
        <option value="30d">Last 30 days</option>
        <option value="60d">Last 60 days</option>
        <option value="90d">Last 90 days</option>
        <option value="all">Full history</option>
        <option value="custom">Custom</option>
      </select>
      {datePreset === "custom" ? (
        <div className="flex items-center gap-1.5 border-l border-[#D3E4F3] pl-2">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setCustomDateRange(e.target.value, endDate)}
            className="bg-transparent text-xs text-[#142E48] focus:outline-none"
            aria-label="Start date"
          />
          <span className="text-[#627D98]">–</span>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setCustomDateRange(startDate, e.target.value)}
            className="bg-transparent text-xs text-[#142E48] focus:outline-none"
            aria-label="End date"
          />
        </div>
      ) : (
        startDate &&
        endDate && (
          <span className="hidden sm:inline border-l border-[#D3E4F3] pl-2 text-[#627D98] tabular-nums">
            {startDate} – {endDate}
          </span>
        )
      )}
    </div>
  );
};
