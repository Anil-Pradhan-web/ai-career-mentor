import React, { useState, useEffect, useCallback, useRef } from "react";
import { Link, useLocation, useNavigate, Outlet } from "react-router-dom";
import {
  LayoutDashboard,
  FileText,
  Map,
  TrendingUp,
  Share2,
  Mic,
  LogOut,
  Flame,
  Menu,
  X,
  ChevronRight,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { getUserStats } from "@/services/user";
import { formatDisplayName } from "@/utils/formatName";

export interface DashboardOutletContext {
  stats: any;
  statsLoading: boolean;
  statsError: boolean;
  refreshStats: () => Promise<void>;
}

const NAV_ITEMS = [
  { href: "/dashboard", icon: LayoutDashboard, label: "Overview" },
  { href: "/dashboard/resume", icon: FileText, label: "Resume ATS" },
  { href: "/dashboard/roadmap", icon: Map, label: "Roadmap" },
  { href: "/dashboard/market", icon: TrendingUp, label: "Market Trends" },
  { href: "/dashboard/linkedin", icon: Share2, label: "LinkedIn" },
  { href: "/dashboard/interview", icon: Mic, label: "AI Interview" },
];

export default function DashboardLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [stats, setStats] = useState<any>(null);
  const [statsLoading, setStatsLoading] = useState<boolean>(true);
  const [statsError, setStatsError] = useState<boolean>(false);
  const hasFetchedOnceRef = useRef(false);

  const refreshStats = useCallback(async () => {
    try {
      const data = await getUserStats();
      setStats(data);
      setStatsError(false);
    } catch {
      setStatsError(true);
    } finally {
      setStatsLoading(false);
    }
  }, []);

  useEffect(() => {
    const onStatsEvent = () => {
      refreshStats();
    };
    window.addEventListener("rateLimitUpdated", onStatsEvent);
    window.addEventListener("roadmapProgressUpdate", onStatsEvent);
    return () => {
      window.removeEventListener("rateLimitUpdated", onStatsEvent);
      window.removeEventListener("roadmapProgressUpdate", onStatsEvent);
    };
  }, [refreshStats]);

  useEffect(() => {
    if (!hasFetchedOnceRef.current || location.pathname === "/dashboard") {
      hasFetchedOnceRef.current = true;
      refreshStats();
    }
  }, [location.pathname, refreshStats]);

  const streak = typeof stats?.streak === "number" ? stats.streak : 0;

  const displayName = user?.name && user.name !== "Administrator"
    ? user.name
    : user?.email
      ? formatDisplayName(user.email.split("@")[0])
      : "User";

  const isInterviewRoute = location.pathname.startsWith("/dashboard/interview");
  const activeNavItem = NAV_ITEMS.find((item) => item.href === location.pathname);
  const initials = displayName.slice(0, 2).toUpperCase();

  return (
    <div className="min-h-screen bg-[#090D16] text-slate-100 flex font-sans">
      {/* ── Mobile Overlay ── */}
      {mobileOpen && (
        <div
          className="fixed inset-0 bg-black/70 backdrop-blur-sm z-40 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* ── Sidebar ── */}
      <aside
        className={`fixed top-0 bottom-0 left-0 w-64 bg-[#0B0F19] border-r border-white/[0.08] flex flex-col z-50 transition-transform duration-300 ease-in-out lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand */}
        <div className="h-16 flex items-center justify-between px-6 border-b border-white/[0.06]">
          <Link to="/dashboard" className="flex items-center gap-2.5 no-underline">
            <img
              src="/icon.svg"
              alt="CareerMentor.ai"
              className="w-8 h-8 rounded-lg shadow-md shadow-blue-500/20 shrink-0"
            />
            <span className="font-display font-semibold text-sm text-slate-100 tracking-tight">
              CareerMentor<span className="text-blue-500">.ai</span>
            </span>
          </Link>
          <button
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden text-slate-400 hover:text-white p-1"
          >
            <X size={18} />
          </button>
        </div>

        {/* Streak & Limit Pill */}
        <div className="px-4 py-3 border-b border-white/[0.04]">
          <div className="flex items-center justify-between p-2.5 rounded-xl bg-slate-900/60 border border-white/[0.06]">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
                <Flame size={14} />
              </div>
              <div>
                <div className="text-[11px] font-semibold text-slate-200">
                  {streak} Day Streak
                </div>
                <div className="text-[9px] text-slate-400">Keep learning daily</div>
              </div>
            </div>
            <span className="text-[10px] font-mono font-medium px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              Active
            </span>
          </div>
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.href;
            return (
              <Link
                key={item.href}
                to={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs font-medium transition-all duration-200 no-underline ${
                  isActive
                    ? "bg-blue-600 text-white shadow-md shadow-blue-600/25 font-semibold"
                    : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60"
                }`}
              >
                <div className="flex items-center gap-3">
                  <Icon size={16} className={isActive ? "text-white" : "text-slate-400"} />
                  <span>{item.label}</span>
                </div>
                {isActive && <ChevronRight size={14} className="text-white/80" />}
              </Link>
            );
          })}
        </nav>

        {/* User Footer */}
        <div className="p-3 border-t border-white/[0.06]">
          <div className="flex items-center justify-between p-2 rounded-xl bg-slate-900/40 border border-white/[0.04]">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center font-bold text-indigo-400 text-xs shrink-0">
                {initials}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-slate-200 truncate">
                  {displayName}
                </div>
                <div className="text-[10px] text-slate-400 truncate">
                  {user?.email || "Active Member"}
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={logout}
              title="Logout"
              aria-label="Logout"
              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 transition-colors"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* ── Main Content Area ── */}
      <div className="flex-1 lg:pl-64 flex flex-col min-h-screen">
        {/* Top Navbar */}
        <header className="h-16 border-b border-white/[0.06] bg-[#090D16]/80 backdrop-blur-md sticky top-0 z-30 px-4 sm:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen(true)}
              className="lg:hidden text-slate-300 hover:text-white p-1 rounded-lg hover:bg-slate-800"
            >
              <Menu size={20} />
            </button>
            <div className="flex items-center gap-2 text-xs font-medium text-slate-400">
              <span>Command Center</span>
              <ChevronRight size={13} className="text-slate-600" />
              <span className="text-slate-200 font-semibold">
                {activeNavItem?.label || "Overview"}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="hidden sm:flex items-center gap-2 px-2.5 py-1 rounded-full bg-slate-800/80 border border-white/[0.06] text-[11px] text-slate-300 font-mono">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              <span>Multi-Agent Core Active</span>
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className={`flex-1 w-full mx-auto ${isInterviewRoute ? "p-3 sm:p-4 md:p-5 max-w-[1600px]" : "p-4 sm:p-6 md:p-8 max-w-7xl"}`}>
          <Outlet context={{ stats, statsLoading, statsError, refreshStats } satisfies DashboardOutletContext} />
        </main>
      </div>
    </div>
  );
}
