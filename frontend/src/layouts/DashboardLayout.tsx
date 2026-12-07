import { useState, type ReactNode } from "react";
import { Activity, LogOut, Menu, Moon, Sun, User, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { NAV_ITEMS, type PageId } from "@/lib/navigation";
import { cn } from "@/lib/utils";
import type { DatasetCatalogEntry, HealthResponse } from "@/types/api";
import { DisclaimerBanner } from "@/components/StateViews";

export function DashboardLayout({
  activePage,
  onSelectPage,
  datasets,
  selectedDatasetId,
  onSelectDatasetId,
  health,
  children,
}: {
  activePage: PageId;
  onSelectPage: (p: PageId) => void;
  datasets: DatasetCatalogEntry[];
  selectedDatasetId: string;
  onSelectDatasetId: (id: string) => void;
  health?: HealthResponse;
  children: ReactNode;
}) {
  const { user, logout, selectedProjectId } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(false);

  const toggleTheme = () => {
    setDarkMode((prev) => {
      const next = !prev;
      document.documentElement.classList.toggle("dark", next);
      return next;
    });
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0a1628] text-slate-100">
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/20 text-cyan-400">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-wide text-white">ResistAI</div>
            <div className="text-[11px] text-cyan-300/80">AMR Intelligence Platform</div>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-slate-400 hover:text-white lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="border-b border-slate-800 px-4 py-3">
        <label htmlFor="dataset-select" className="block text-[11px] font-medium uppercase tracking-wider text-slate-400">
          Active Cohort Dataset
        </label>
        <select
          id="dataset-select"
          value={selectedDatasetId}
          onChange={(e) => onSelectDatasetId(e.target.value)}
          className="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#12233d] px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
        >
          {datasets.map((d) => (
            <option key={d.dataset_id} value={d.dataset_id}>
              {d.dataset_name} ({d.provenance})
            </option>
          ))}
        </select>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2.5 py-3" aria-label="Primary Navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = item.id === activePage;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectPage(item.id);
                setMobileOpen(false);
              }}
              className={cn(
                "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium transition-colors",
                active
                  ? "bg-cyan-500/20 text-cyan-300"
                  : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
              )}
            >
              <Icon className={cn("h-4 w-4 shrink-0", active ? "text-cyan-400" : "text-slate-400")} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-3 text-[11px] text-slate-400">
        <div className="flex items-center justify-between">
          <span>FastAPI Status</span>
          <span
            className={cn(
              "inline-flex items-center gap-1 font-medium",
              health?.status === "ok" ? "text-emerald-400" : "text-amber-400"
            )}
          >
            <span className={cn("h-2 w-2 rounded-full", health?.status === "ok" ? "bg-emerald-400" : "bg-amber-400")} />
            {health?.status === "ok" ? "Connected" : "Checking..."}
          </span>
        </div>
        {health && (
          <div className="mt-1 text-[10px] text-slate-500">
            {health.primary_models_count} primary + {health.exploratory_models_count} exploratory models
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div className="flex-1 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 lg:hidden dark:border-slate-700 dark:text-slate-300"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-base font-semibold text-slate-900 dark:text-white">
              {NAV_ITEMS.find((n) => n.id === activePage)?.label ?? "Account"}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            {user ? (
              <div className="flex items-center gap-2 text-xs">
                <span className="hidden items-center gap-1 rounded-md bg-slate-100 px-2.5 py-1 font-medium text-slate-700 sm:inline-flex dark:bg-slate-800 dark:text-slate-200">
                  <User className="h-3.5 w-3.5 text-cyan-600" />
                  {user.email}
                  {selectedProjectId ? " (Project Active)" : ""}
                </span>
                <button
                  type="button"
                  onClick={logout}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => onSelectPage("auth")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-cyan-700"
              >
                <User className="h-3.5 w-3.5" />
                Sign In / Register
              </button>
            )}
            <button
              type="button"
              onClick={toggleTheme}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              aria-label="Toggle color theme"
            >
              {darkMode ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
              <span>{darkMode ? "Light" : "Dark"}</span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 space-y-5 p-4 lg:p-6">
          <DisclaimerBanner compact />
          {children}
        </main>
      </div>
    </div>
  );
}
