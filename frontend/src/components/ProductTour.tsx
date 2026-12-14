import React, { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Compass, X } from "lucide-react";
import { useApp } from "../context/AppContext";

const TOUR_STEPS = [
  {
    title: "1. Upload business CSV files",
    route: "/data",
    description: "Upload Sales, Inventory, and Products CSV files or download sample column templates.",
  },
  {
    title: "2. Validate and analyze business data",
    route: "/data",
    description: "Click Validate Data to check every row for errors, then click Analyze Business.",
  },
  {
    title: "3. Understand current sales performance",
    route: "/analytics",
    description: "Review revenue trends, category shares, and product-level sales metrics.",
  },
  {
    title: "4. Identify unusual changes",
    route: "/analytics",
    description: "Inspect Unusual Sales spikes and drops flagged automatically without altering history.",
  },
  {
    title: "5. Predict future product demand",
    route: "/forecast",
    description: "Compare historical vs expected sales across 7, 15, or 30 days.",
  },
  {
    title: "6. Detect upcoming stock shortages",
    route: "/inventory",
    description: "Check Critical and Low Stock tabs to see how many days stock will last.",
  },
  {
    title: "7. Identify excess inventory",
    route: "/inventory",
    description: "Use Overstock and Slow Moving tabs to locate money blocked in excess stock.",
  },
  {
    title: "8. Generate an affordable purchasing plan",
    route: "/purchase-planner",
    description: "Enter your INR budget to prioritize urgent purchases within what you can afford.",
  },
  {
    title: "9. Simulate a business scenario",
    route: "/simulator",
    description: "Test demand changes or supplier delays side-by-side without changing your real data.",
  },
  {
    title: "10. Ask the AI Advisor for an explanation",
    route: "/advisor",
    description: "Ask plain-language questions grounded strictly in your calculated business numbers.",
  },
];

export const ProductTour: React.FC = () => {
  const { tourOpen, tourStep, setTourStep, closeTour } = useApp();
  const navigate = useNavigate();
  const current = TOUR_STEPS[tourStep] ?? TOUR_STEPS[0];

  useEffect(() => {
    if (tourOpen && current) {
      navigate(current.route);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tourOpen, tourStep]);

  if (!tourOpen) return null;

  const isFirst = tourStep === 0;
  const isLast = tourStep === TOUR_STEPS.length - 1;

  return (
    <div
      className="aqua-frosted fixed bottom-5 left-1/2 z-50 w-[92vw] max-w-md -translate-x-1/2 p-5 shadow-2xl"
      role="dialog"
      aria-label="Product Tour"
    >
      <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-[#1559CE]">
        <span className="inline-flex items-center gap-1.5">
          <Compass className="h-3.5 w-3.5" />
          Product Tour · Step {tourStep + 1} of {TOUR_STEPS.length}
        </span>
        <button
          type="button"
          onClick={closeTour}
          aria-label="Close product tour"
          className="rounded-full p-1 text-[#627D98] hover:bg-[#E8F2FC] hover:text-[#142E48]"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <h3 className="mt-2 text-sm font-bold text-[#142E48]">{current.title}</h3>
      <p className="mt-1 text-xs text-[#627D98] leading-relaxed">{current.description}</p>

      <div className="mt-4 flex items-center justify-between border-t border-[#D3E4F3] pt-3">
        <button type="button" onClick={closeTour} className="text-xs font-medium text-[#627D98] hover:text-[#142E48]">
          Skip
        </button>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={isFirst}
            onClick={() => setTourStep(Math.max(0, tourStep - 1))}
            className="btn-aqua-secondary px-3.5 py-1.5 text-xs"
          >
            Previous
          </button>
          {!isLast ? (
            <button
              type="button"
              onClick={() => setTourStep(Math.min(TOUR_STEPS.length - 1, tourStep + 1))}
              className="btn-aqua-primary px-4 py-1.5 text-xs"
            >
              Next
            </button>
          ) : (
            <button type="button" onClick={closeTour} className="btn-aqua-primary px-4 py-1.5 text-xs">
              Finish
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
