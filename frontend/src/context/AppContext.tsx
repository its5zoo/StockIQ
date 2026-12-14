import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AdvisorResponse, api, DatasetStatus } from "../lib/api";

export interface ToastItem {
  id: string;
  message: string;
  type: "success" | "error" | "warning" | "info";
}

export interface ChatEntry {
  id: string;
  role: "user" | "assistant";
  text: string;
  structured?: AdvisorResponse;
}

export type DatePreset = "30d" | "60d" | "90d" | "all" | "custom";

interface AppContextValue {
  status: DatasetStatus | null;
  statusLoading: boolean;
  refreshStatus: () => Promise<void>;
  resetWorkspace: () => Promise<void>;
  workspaceVersion: number;
  datePreset: DatePreset;
  setDatePreset: (p: DatePreset) => void;
  startDate: string;
  endDate: string;
  setCustomDateRange: (start: string, end: string) => void;
  drawerProductId: string | null;
  openProductDrawer: (productId: string) => void;
  closeProductDrawer: () => void;
  advisorMessages: ChatEntry[];
  setAdvisorMessages: React.Dispatch<React.SetStateAction<ChatEntry[]>>;
  tourOpen: boolean;
  tourStep: number;
  startTour: () => void;
  closeTour: () => void;
  setTourStep: (step: number) => void;
  toasts: ToastItem[];
  addToast: (message: string, type?: ToastItem["type"]) => void;
  removeToast: (id: string) => void;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

function shiftDays(isoDate: string, deltaDays: number): string {
  const dt = new Date(`${isoDate}T00:00:00Z`);
  dt.setUTCDate(dt.getUTCDate() + deltaDays);
  return dt.toISOString().slice(0, 10);
}

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [status, setStatus] = useState<DatasetStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [workspaceVersion, setWorkspaceVersion] = useState(0);
  const [datePreset, setDatePresetState] = useState<DatePreset>("90d");
  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [drawerProductId, setDrawerProductId] = useState<string | null>(null);
  const [advisorMessages, setAdvisorMessages] = useState<ChatEntry[]>([]);
  const [tourOpen, setTourOpen] = useState(false);
  const [tourStep, setTourStep] = useState(0);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (message: string, type: ToastItem["type"] = "info") => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, message, type }]);
      setTimeout(() => removeToast(id), 4500);
    },
    [removeToast]
  );

  const applyPresetRange = useCallback((preset: DatePreset, minD: string | null, maxD: string | null) => {
    if (!minD || !maxD) return;
    setEndDate(maxD);
    if (preset === "all") {
      setStartDate(minD);
    } else if (preset === "30d") {
      const s = shiftDays(maxD, -29);
      setStartDate(s < minD ? minD : s);
    } else if (preset === "60d") {
      const s = shiftDays(maxD, -59);
      setStartDate(s < minD ? minD : s);
    } else if (preset === "90d") {
      const s = shiftDays(maxD, -89);
      setStartDate(s < minD ? minD : s);
    }
  }, []);

  const refreshStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      const st = await api.datasetStatus();
      setStatus(st);
      if (st.loaded && st.date_min && st.date_max) {
        applyPresetRange(datePreset, st.date_min, st.date_max);
      } else {
        setStartDate("");
        setEndDate("");
      }
      setWorkspaceVersion((v) => v + 1);
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to fetch workspace status", "error");
    } finally {
      setStatusLoading(false);
    }
  }, [addToast, applyPresetRange, datePreset]);

  const resetWorkspace = useCallback(async () => {
    try {
      await api.resetWorkspace();
      setDrawerProductId(null);
      setAdvisorMessages([]);
      setStartDate("");
      setEndDate("");
      setStatus({
        loaded: false,
        is_demo: false,
        dataset_label: "No dataset loaded",
        loaded_at: null,
        date_min: null,
        date_max: null,
        categories: [],
        files: {},
        counts: {},
      });
      setWorkspaceVersion((v) => v + 1);
      addToast("Workspace cleared. Ready for new CSV upload.", "success");
    } catch (err) {
      addToast(err instanceof Error ? err.message : "Failed to reset workspace", "error");
    }
  }, [addToast]);

  useEffect(() => {
    refreshStatus();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const setDatePreset = useCallback(
    (p: DatePreset) => {
      setDatePresetState(p);
      if (p !== "custom" && status?.date_min && status?.date_max) {
        applyPresetRange(p, status.date_min, status.date_max);
      }
    },
    [applyPresetRange, status]
  );

  const setCustomDateRange = useCallback((start: string, end: string) => {
    setDatePresetState("custom");
    setStartDate(start);
    setEndDate(end);
  }, []);

  return (
    <AppContext.Provider
      value={{
        status,
        statusLoading,
        refreshStatus,
        resetWorkspace,
        workspaceVersion,
        datePreset,
        setDatePreset,
        startDate,
        endDate,
        setCustomDateRange,
        drawerProductId,
        openProductDrawer: (id) => setDrawerProductId(id),
        closeProductDrawer: () => setDrawerProductId(null),
        advisorMessages,
        setAdvisorMessages,
        tourOpen,
        tourStep,
        startTour: () => {
          setTourStep(0);
          setTourOpen(true);
        },
        closeTour: () => setTourOpen(false),
        setTourStep,
        toasts,
        addToast,
        removeToast,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
