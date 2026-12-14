import React, { useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  Compass,
  Database,
  Droplets,
  LayoutDashboard,
  Menu,
  Package,
  RotateCcw,
  Search,
  ShoppingBag,
  SlidersHorizontal,
  TrendingUp,
  Upload,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { ProductDetailDrawer } from "./ProductDetailDrawer";
import { ProductTour } from "./ProductTour";

const MAIN_NAV_ITEMS = [
  { to: "/", label: "Overview", desc: "Executive summary & urgent actions", icon: LayoutDashboard },
  { to: "/analytics", label: "Sales Analytics", desc: "Revenue trends & unusual shifts", icon: BarChart3 },
  { to: "/forecast", label: "Demand Forecast", desc: "Expected future product demand", icon: TrendingUp },
  { to: "/inventory", label: "Inventory Health", desc: "Stock runway & risk categories", icon: Package },
  { to: "/purchase-planner", label: "Purchase Planner", desc: "Budget-aware order allocation", icon: ShoppingBag },
  { to: "/simulator", label: "What-if Simulator", desc: "Test demand & supplier scenarios", icon: SlidersHorizontal },
  { to: "/advisor", label: "AI Advisor", desc: "Plain-language business guidance", icon: Bot },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [confirmResetOpen, setConfirmResetOpen] = useState(false);
  const [headerSearch, setHeaderSearch] = useState("");
  const location = useLocation();
  const navigate = useNavigate();
  const {
    status,
    resetWorkspace,
    drawerProductId,
    closeProductDrawer,
    startTour,
    toasts,
    removeToast,
  } = useApp();

  const allNav = [
    ...MAIN_NAV_ITEMS,
    { to: "/data", label: "Manage Data", desc: "Upload & validate CSV files", icon: Database },
  ];
  const currentNav = allNav.find((n) => n.to === location.pathname) ?? MAIN_NAV_ITEMS[0];

  const navLinkClass = (isActive: boolean) =>
    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#1D4ED8] ${
      isActive
        ? "bg-[#EFF6FF] text-[#1D4ED8] font-semibold"
        : "text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F172A]"
    }`;

  const renderSidebarBody = (isMobile = false) => (
    <div className="flex flex-1 flex-col justify-between py-3">
      <nav className="space-y-1 px-2.5" aria-label="Main Navigation">
        {MAIN_NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              onClick={() => isMobile && setMobileOpen(false)}
              className={({ isActive }) => navLinkClass(isActive)}
              title={collapsed && !isMobile ? item.label : undefined}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {(!collapsed || isMobile) && <span className="truncate">{item.label}</span>}
            </NavLink>
          );
        })}
      </nav>

      <div className="space-y-1 border-t border-[#D3E4F3] px-2.5 pt-3 mt-4">
        <NavLink
          to="/data"
          onClick={() => isMobile && setMobileOpen(false)}
          className={({ isActive }) => navLinkClass(isActive)}
          title={collapsed && !isMobile ? "Manage Data" : undefined}
        >
          <Database className="h-4 w-4 shrink-0" />
          {(!collapsed || isMobile) && <span className="truncate">Manage Data</span>}
        </NavLink>

        {status?.loaded && (
          <button
            type="button"
            onClick={() => {
              if (isMobile) setMobileOpen(false);
              setConfirmResetOpen(true);
            }}
            className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-[13px] font-medium text-[#D85A59] hover:bg-[#FDF1F1] transition-colors"
            title={collapsed && !isMobile ? "Reset Workspace" : undefined}
          >
            <RotateCcw className="h-4 w-4 shrink-0" />
            {(!collapsed || isMobile) && <span>Reset Workspace</span>}
          </button>
        )}
      </div>
    </div>
  );

  const handleHeaderSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = headerSearch.trim();
    if (!status?.loaded) {
      navigate("/data");
      return;
    }
    navigate(q ? `/inventory?q=${encodeURIComponent(q)}` : "/inventory");
  };

  return (
    <div className="min-h-screen p-3 sm:p-4 lg:p-5">
      <div className="mx-auto flex max-w-[1460px] gap-4 lg:gap-5">
        {/* Floating Desktop Sidebar */}
        <aside
          className={`hidden lg:flex flex-col aqua-frosted sticky top-5 h-[calc(100vh-2.5rem)] shrink-0 transition-all duration-200 ${
            collapsed ? "w-[74px]" : "w-[232px]"
          }`}
        >
          <div className="flex h-16 items-center justify-between border-b border-[#D3E4F3] px-3.5">
            <Link to="/" className="flex items-center gap-2.5 overflow-hidden">
              <span
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl text-white shadow-sm"
                style={{ background: "linear-gradient(135deg, #75D7FA 0%, #3195EC 45%, #1559CE 100%)" }}
              >
                <Droplets className="h-4 w-4" />
              </span>
              {!collapsed && (
                <div className="leading-tight">
                  <span className="block text-sm font-bold tracking-tight text-[#142E48]">StockIQ</span>
                  <span className="block text-[10px] font-medium text-[#627D98]">MSME Intelligence</span>
                </div>
              )}
            </Link>
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              className="rounded-lg p-1 text-[#627D98] hover:bg-[#E8F2FC] hover:text-[#142E48]"
            >
              {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </button>
          </div>
          {renderSidebarBody(false)}
        </aside>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-40 flex lg:hidden">
            <div className="fixed inset-0 bg-[#142E48]/25 backdrop-blur-[2px]" onClick={() => setMobileOpen(false)} />
            <aside className="relative z-50 m-3 flex w-[236px] flex-col aqua-frosted">
              <div className="flex h-14 items-center justify-between border-b border-[#D3E4F3] px-4">
                <div className="flex items-center gap-2">
                  <span
                    className="flex h-7 w-7 items-center justify-center rounded-lg text-white"
                    style={{ background: "linear-gradient(135deg, #3195EC 0%, #1559CE 100%)" }}
                  >
                    <Droplets className="h-3.5 w-3.5" />
                  </span>
                  <span className="text-sm font-bold text-[#142E48]">StockIQ</span>
                </div>
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation menu"
                  className="rounded-lg p-1 text-[#627D98] hover:text-[#142E48]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              {renderSidebarBody(true)}
            </aside>
          </div>
        )}

        {/* Main Content Column */}
        <div className="flex min-w-0 flex-1 flex-col gap-4 lg:gap-5">
          {/* Compact Floating Header */}
          <header className="aqua-frosted flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
            <div className="flex items-center gap-3 min-w-0">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation menu"
                className="rounded-xl border border-[#D3E4F3] bg-white p-2 text-[#627D98] lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
              <div className="min-w-0">
                <h1 className="text-base font-bold tracking-tight text-[#142E48] truncate">{currentNav.label}</h1>
                <p className="text-[11px] text-[#627D98] truncate">{currentNav.desc}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {/* Compact Search Input */}
              <form onSubmit={handleHeaderSearch} className="relative hidden md:block">
                <Search className="pointer-events-none absolute left-3 top-2 h-3.5 w-3.5 text-[#64748B]" />
                <input
                  type="text"
                  value={headerSearch}
                  onChange={(e) => setHeaderSearch(e.target.value)}
                  placeholder="Search SKU or product..."
                  aria-label="Quick product search"
                  className="w-48 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] pl-8 pr-3 py-1.5 text-xs text-[#0F172A] placeholder:text-[#64748B] focus:border-[#2563EB] focus:bg-white focus:outline-none"
                />
              </form>

              <span className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1.5 text-xs font-medium text-[#64748B]">
                <span
                  className={`h-1.5 w-1.5 rounded-full ${status?.loaded ? "bg-[#16A34A]" : "bg-[#94A3B8]"}`}
                />
                {status?.loaded
                  ? `${status.counts.products ?? 0} products · ${status.counts.sales ?? 0} sales`
                  : "Empty workspace"}
              </span>

              <button
                type="button"
                onClick={startTour}
                className="btn-aqua-secondary hidden xl:inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
              >
                <Compass className="h-3.5 w-3.5 text-[#1559CE]" />
                <span>Start Product Tour</span>
              </button>

              <Link to="/data" className="btn-aqua-primary inline-flex items-center gap-1.5 px-4 py-1.5 text-xs">
                <Upload className="h-3.5 w-3.5" />
                <span>Upload Data</span>
              </Link>
            </div>
          </header>

          <main className="min-w-0 flex-1">{children}</main>
        </div>
      </div>

      {/* Reset Confirmation Modal */}
      {confirmResetOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#142E48]/30 backdrop-blur-[2px] p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Confirm Reset Workspace"
        >
          <div className="aqua-frosted w-full max-w-md p-6">
            <h2 className="text-base font-bold text-[#142E48]">Reset Workspace</h2>
            <p className="mt-2 text-xs text-[#627D98] leading-relaxed">
              This clears all uploaded sales, inventory, products, forecasts, and AI Advisor conversation history.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmResetOpen(false)}
                className="btn-aqua-secondary px-4 py-1.5 text-xs"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={async () => {
                  setConfirmResetOpen(false);
                  await resetWorkspace();
                  navigate("/");
                }}
                className="rounded-full bg-[#D85A59] px-4 py-1.5 text-xs font-semibold text-white hover:opacity-95"
              >
                Confirm Reset
              </button>
            </div>
          </div>
        </div>
      )}

      <ProductDetailDrawer productId={drawerProductId} onClose={closeProductDrawer} />
      <ProductTour />

      {/* Aqua Toast Notifications */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className="aqua-frosted flex items-center justify-between gap-3 px-4 py-2.5 text-xs font-medium text-[#142E48]"
          >
            <div className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full shrink-0 ${
                  t.type === "error"
                    ? "bg-[#D85A59]"
                    : t.type === "warning"
                    ? "bg-[#D99A3D]"
                    : t.type === "success"
                    ? "bg-[#168C80]"
                    : "bg-[#3195EC]"
                }`}
              />
              <span>{t.message}</span>
            </div>
            <button
              type="button"
              onClick={() => removeToast(t.id)}
              aria-label="Dismiss notification"
              className="text-[#627D98] hover:text-[#142E48]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
