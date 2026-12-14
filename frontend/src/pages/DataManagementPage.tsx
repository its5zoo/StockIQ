import React from "react";
import { Download } from "lucide-react";
import { api } from "../lib/api";
import { OnboardingUpload } from "../components/OnboardingUpload";

export const DataManagementPage: React.FC = () => {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs font-medium text-[#627D98]">
          Upload, validate, and analyze your Sales, Inventory, and Products CSV files.
        </p>
        <div className="flex flex-wrap gap-2">
          {(["sales", "inventory", "products"] as const).map((fk) => (
            <a
              key={fk}
              href={api.templateUrl(fk)}
              className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5 text-[#1559CE]" /> {fk}.csv template
            </a>
          ))}
        </div>
      </div>

      <OnboardingUpload showIntro={false} />
    </div>
  );
};
