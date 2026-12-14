import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, Download, FileSpreadsheet, Trash2, Upload } from "lucide-react";
import { api, ValidationReport } from "../lib/api";
import { useApp } from "../context/AppContext";
import { formatBytes } from "../lib/format";
import { AquaCard } from "./AquaCard";

type FileKey = "sales" | "inventory" | "products";

const FILE_SPECS: { key: FileKey; title: string; columns: string }[] = [
  {
    key: "sales",
    title: "Sales CSV",
    columns: "transaction_id, date, product_id, quantity, selling_price, sales_value",
  },
  {
    key: "inventory",
    title: "Inventory CSV",
    columns: "product_id, current_stock, reorder_level, unit_cost, supplier_lead_time, snapshot_date",
  },
  {
    key: "products",
    title: "Products CSV",
    columns: "product_id, product_name, category, unit, launch_date, status",
  },
];

export const OnboardingUpload: React.FC<{
  showIntro?: boolean;
  onAnalyzed?: () => void;
}> = ({ showIntro = true, onAnalyzed }) => {
  const { status, refreshStatus, workspaceVersion, addToast } = useApp();
  const navigate = useNavigate();
  const [selectedFiles, setSelectedFiles] = useState<Record<FileKey, File | null>>({
    sales: null,
    inventory: null,
    products: null,
  });
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [validatedReady, setValidatedReady] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!status?.loaded) {
      setSelectedFiles({ sales: null, inventory: null, products: null });
      setReport(null);
      setValidatedReady(false);
    } else {
      api
        .datasetValidation()
        .then((rep) => setReport(rep))
        .catch(() => setReport(null));
    }
  }, [status?.loaded, workspaceVersion]);

  const setFile = (key: FileKey, file: File | null) => {
    setSelectedFiles((prev) => ({ ...prev, [key]: file }));
    setValidatedReady(false);
  };

  const allThreeSelected = Boolean(selectedFiles.sales && selectedFiles.inventory && selectedFiles.products);
  const canReplaceExisting = Boolean(
    status?.loaded && (selectedFiles.sales || selectedFiles.inventory || selectedFiles.products)
  );
  const canValidate = allThreeSelected || canReplaceExisting;
  const canAnalyze = validatedReady && Boolean(report?.is_valid);

  const handleValidate = async () => {
    if (!canValidate) {
      addToast("Select Sales, Inventory, and Products CSV files first.", "warning");
      return;
    }
    setBusy(true);
    try {
      const rep = await api.uploadDatasets(selectedFiles, true);
      setReport(rep);
      setValidatedReady(rep.is_valid);
      addToast(
        rep.total_rejected > 0
          ? `Validated: ${rep.total_accepted} accepted, ${rep.total_rejected} rejected.`
          : `Validated ${rep.total_accepted} records.`,
        rep.total_rejected > 0 ? "warning" : "success"
      );
    } catch (err: any) {
      setValidatedReady(false);
      if (err?.detail && err.detail.files) {
        setReport(err.detail as ValidationReport);
      }
      addToast("Validation failed. Review the row errors below.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleAnalyze = async () => {
    if (!canAnalyze) return;
    setBusy(true);
    try {
      const rep = await api.uploadDatasets(selectedFiles, false);
      setReport(rep);
      await refreshStatus();
      addToast(`Analyzed ${rep.total_accepted} records.`, "success");
      if (onAnalyzed) {
        onAnalyzed();
      } else {
        navigate("/");
      }
    } catch (err: any) {
      setValidatedReady(false);
      if (err?.detail && err.detail.files) {
        setReport(err.detail as ValidationReport);
      }
      addToast("Analysis failed — previous valid data preserved.", "error");
    } finally {
      setBusy(false);
    }
  };

  const handleDrop = (key: FileKey, e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0];
    if (f) setFile(key, f);
  };

  const hasIssues = Boolean(
    report && (!report.is_valid || report.total_rejected > 0 || report.total_warnings > 0)
  );

  return (
    <div className="space-y-5">
      {showIntro && (
        <AquaCard variant="frosted" className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="max-w-xl">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[#1D4ED8]">
                Empty Workspace · Ready for CSV Upload
              </span>
              <h2 className="mt-1.5 text-lg font-bold tracking-tight text-[#0F172A]">
                Upload your business data to begin
              </h2>
              <p className="mt-1 text-xs text-[#64748B] leading-relaxed">
                Upload Sales, Inventory, and Products CSV files. StockIQ validates every row, forecasts demand, flags
                stockout risks, and builds budget-aware purchase plans.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {(["sales", "inventory", "products"] as FileKey[]).map((fk) => (
                <a
                  key={fk}
                  href={api.templateUrl(fk)}
                  className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
                >
                  <Download className="h-3.5 w-3.5 text-[#1D4ED8]" /> {fk}.csv
                </a>
              ))}
            </div>
          </div>
        </AquaCard>
      )}

      {/* Clean White Upload Cards with Subtle Blue Accents */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {FILE_SPECS.map((spec) => {
          const picked = selectedFiles[spec.key];
          const meta = status?.files?.[spec.key];
          const repFile = report?.files?.[spec.key];
          const displayFilename = picked ? picked.name : meta?.filename || "No file selected";
          const displaySize = picked ? formatBytes(picked.size) : meta ? formatBytes(meta.file_size_bytes) : "—";
          const displayRows = picked
            ? repFile
              ? `${repFile.accepted_rows}/${repFile.total_rows} valid`
              : "Staged"
            : repFile
            ? `${repFile.accepted_rows}/${repFile.total_rows} rows`
            : "—";

          return (
            <div
              key={spec.key}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => handleDrop(spec.key, e)}
              className="aqua-frosted p-5 flex flex-col justify-between"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EFF6FF] text-[#1D4ED8]">
                      <FileSpreadsheet className="h-4 w-4" />
                    </span>
                    <h3 className="text-sm font-semibold text-[#0F172A]">{spec.title}</h3>
                  </div>
                  {repFile && (
                    <span
                      className={`text-xs font-semibold ${
                        repFile.valid ? "text-[#16A34A]" : "text-[#DC2626]"
                      }`}
                    >
                      {repFile.valid ? "Valid" : "Invalid"}
                    </span>
                  )}
                </div>

                <p className="mt-2 text-[11px] font-mono text-[#64748B] leading-relaxed">{spec.columns}</p>

                <label className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#93C5FD] bg-[#F8FBFF] px-4 py-5 text-center hover:border-[#2563EB] transition-colors">
                  <Upload className="h-5 w-5 text-[#1D4ED8]" />
                  <span className="mt-1.5 text-xs font-semibold text-[#0F172A]">
                    {picked ? "Replace CSV file" : "Drop CSV here or browse"}
                  </span>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    data-testid={`upload-${spec.key}`}
                    className="hidden"
                    onChange={(e) => setFile(spec.key, e.target.files?.[0] || null)}
                  />
                </label>

                <div className="mt-4 space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-[#627D98]">File</span>
                    <span className="font-semibold text-[#142E48] truncate max-w-[165px]">{displayFilename}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#627D98]">Size</span>
                    <span className="tabular-nums text-[#142E48]">{displaySize}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#627D98]">Rows</span>
                    <span className="tabular-nums text-[#142E48]">{displayRows}</span>
                  </div>
                </div>
              </div>

              {picked && (
                <div className="mt-3 flex justify-end border-t border-[#D3E4F3] pt-2.5">
                  <button
                    type="button"
                    onClick={() => setFile(spec.key, null)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-[#D85A59] hover:underline"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Remove
                  </button>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Central Action Bar */}
      <div className="aqua-frosted flex flex-wrap items-center justify-between gap-3 px-5 py-4">
        <div className="text-xs text-[#627D98]">
          {busy
            ? "Validating & processing records..."
            : !canValidate
            ? "Upload Sales, Inventory, and Products CSV files to begin."
            : !canAnalyze
            ? "Step 2: Click Validate Data to verify all records."
            : "Validation passed. Click Analyze Business to populate the dashboard."}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {report && report.total_rejected > 0 && (
            <a
              href={api.exportUrl("rejected_records")}
              className="btn-aqua-secondary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs text-[#D85A59]"
            >
              <Download className="h-3.5 w-3.5" /> Rejected ({report.total_rejected})
            </a>
          )}
          <button
            type="button"
            disabled={busy || !canValidate}
            onClick={handleValidate}
            className="btn-aqua-secondary px-4 py-2 text-xs"
          >
            Validate Data
          </button>
          <button
            type="button"
            disabled={busy || !canAnalyze}
            onClick={handleAnalyze}
            className="btn-aqua-primary inline-flex items-center gap-1.5 px-5 py-2 text-xs"
          >
            <Check className="h-3.5 w-3.5" /> Analyze Business
          </button>
        </div>
      </div>

      {/* Validation Results */}
      {report && (
        <div className="aqua-frosted overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3.5 text-xs">
            <div>
              <span className="font-bold text-[#142E48]">Validation Summary: </span>
              <span className="text-[#627D98] tabular-nums">
                {report.total_accepted} accepted / {report.total_rows} total rows ({report.total_rejected} rejected)
              </span>
            </div>
            <span
              className={`rounded-full px-3 py-0.5 font-semibold ${
                report.is_valid ? "bg-[#EBF7F5] text-[#168C80]" : "bg-[#FDF1F1] text-[#D85A59]"
              }`}
            >
              {report.is_valid ? "Validation Passed" : "Validation Failed"}
            </span>
          </div>

          {hasIssues && (
            <div className="border-t border-[#D3E4F3] p-5 space-y-3">
              {report.summary_warnings.map((w, i) => (
                <p key={i} className="text-xs text-[#B87D22]">
                  • {w}
                </p>
              ))}
              {Object.entries(report.files).map(([fkey, frep]) =>
                frep.issues.length > 0 ? (
                  <div key={fkey} className="rounded-xl border border-[#D3E4F3] bg-white p-3.5">
                    <p className="text-xs font-bold uppercase text-[#142E48]">
                      {fkey}.csv ({frep.rejected_rows} rejected, {frep.warning_count} warning)
                    </p>
                    <div className="mt-2 max-h-40 overflow-y-auto divide-y divide-[#E8F2FC] text-xs">
                      {frep.issues.slice(0, 30).map((iss, idx) => (
                        <div key={idx} className="flex items-start justify-between gap-3 py-1.5">
                          <span className={iss.severity === "error" ? "text-[#D85A59]" : "text-[#B87D22]"}>
                            Row {iss.row_number}: [{iss.code}] {iss.message}
                          </span>
                          {iss.raw_value && (
                            <span className="font-mono text-[11px] text-[#627D98]">{iss.raw_value}</span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
