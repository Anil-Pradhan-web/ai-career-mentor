import React, { useCallback, useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import {
  FileText,
  Map,
  TrendingUp,
  Share2,
  Mic,
  Flame,
  Zap,
  CheckCircle2,
  AlertCircle,
  RotateCcw,
  Clock,
  ArrowUpRight,
  ChevronRight,
} from "lucide-react";
import { getUserStats } from "@/services/user";
import { useAuth } from "@/context/AuthContext";
import { formatDisplayName } from "@/utils/formatName";
import type { DashboardOutletContext } from "@/components/layout/DashboardLayout";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Cell,
} from "recharts";

const FEATURE_LIMITS = [
  { key: "resume", label: "Resume Scans", defaultLimit: 1, icon: FileText, color: "#3b82f6", href: "/dashboard/resume" },
  { key: "roadmap", label: "Career Roadmaps", defaultLimit: 1, icon: Map, color: "#8b5cf6", href: "/dashboard/roadmap" },
  { key: "market", label: "Market Trends", defaultLimit: 1, icon: TrendingUp, color: "#10b981", href: "/dashboard/market" },
  { key: "linkedin", label: "LinkedIn Strategies", defaultLimit: 1, icon: Share2, color: "#6366f1", href: "/dashboard/linkedin" },
  { key: "interview", label: "Mock Interviews", defaultLimit: 1, icon: Mic, color: "#06b6d4", href: "/dashboard/interview" },
];

interface ActivityPoint {
  day?: string;
  week?: string;
  actions: number;
}

function formatCooldown(seconds?: number): string | null {
  if (!seconds || seconds <= 0) return null;
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  if (days > 0) return `${days}d ${hours}h lock`;
  if (hours > 0) return `${hours}h lock`;
  return "<1h lock";
}

function formatRelativeTime(isoString?: string): string {
  if (!isoString) return "";
  const ts = new Date(isoString).getTime();
  if (Number.isNaN(ts)) return "";
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 60) return "Just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  return `${Math.floor(diffHr / 24)}d ago`;
}

function CustomVelocityTooltip({ active, payload, label }: any) {
  if (!active || !payload || !payload.length) return null;
  const count = Number(payload[0]?.value ?? 0);
  return (
    <div className="rounded-xl bg-[#0B1120]/95 backdrop-blur-md border border-blue-500/35 px-3.5 py-2.5 shadow-xl shadow-black/50">
      <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
        {label}
      </div>
      <div className="mt-0.5 flex items-baseline gap-1.5">
        <span className="text-base font-display font-bold text-slate-50">{count}</span>
        <span className="text-xs font-medium text-blue-400">
          {count === 1 ? "action" : "actions"}
        </span>
      </div>
    </div>
  );
}

export default function OverviewPage() {
  const { user } = useAuth();
  const outletCtx = useOutletContext<DashboardOutletContext | undefined>();
  const [fallbackStats, setFallbackStats] = useState<any>(null);
  const [fallbackLoading, setFallbackLoading] = useState(!outletCtx);
  const [fallbackError, setFallbackError] = useState(false);
  const [chartRange, setChartRange] = useState<"7d" | "4w">("7d");

  const fetchFallbackStats = useCallback(() => {
    setFallbackLoading(true);
    setFallbackError(false);
    getUserStats()
      .then((data) => {
        setFallbackStats(data);
        setFallbackError(false);
      })
      .catch((err) => {
        console.error("Failed to load user stats:", err);
        setFallbackError(true);
      })
      .finally(() => {
        setFallbackLoading(false);
      });
  }, []);

  useEffect(() => {
    if (outletCtx) return;
    fetchFallbackStats();
  }, [outletCtx, fetchFallbackStats]);

  const stats = outletCtx ? outletCtx.stats : fallbackStats;
  const loading = outletCtx ? outletCtx.statsLoading : fallbackLoading;
  const statsError = outletCtx ? outletCtx.statsError : fallbackError;
  const handleRetryStats = () => {
    if (outletCtx) {
      outletCtx.refreshStats();
    } else {
      fetchFallbackStats();
    }
  };

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";

  const displayName = user?.name && user.name !== "Administrator"
    ? user.name
    : user?.email
      ? formatDisplayName(user.email.split("@")[0])
      : "Engineer";

  const streak = typeof stats?.streak === "number" ? stats.streak : 0;
  const todayActions = stats?.todayActionCount || 0;
  const usageToday = stats?.usageToday || {};
  const dailyLimits = stats?.dailyLimits || {};
  const gapBlocks = stats?.gapBlocks || {};

  const weeklyData: ActivityPoint[] = stats?.weeklyActivity?.length
    ? stats.weeklyActivity
    : [];
  const monthlyData: ActivityPoint[] = stats?.monthlyActivity?.length
    ? stats.monthlyActivity
    : [];

  const activeChartData = chartRange === "7d" ? weeklyData : monthlyData;
  const periodTotal = activeChartData.reduce((sum, item) => sum + (Number(item.actions) || 0), 0);
  const weeklyTotal = weeklyData.reduce((sum, item) => sum + (Number(item.actions) || 0), 0);

  const rawAts = stats?.lastResumeAnalysis?.analysis?.ats_score ?? stats?.lastResumeAnalysis?.ats_score;
  const lastAtsScore = typeof rawAts === "number" && !Number.isNaN(rawAts) ? Math.round(rawAts) : null;
  const atsTierLabel =
    lastAtsScore === null
      ? null
      : lastAtsScore >= 80
        ? "Strong ATS Fit"
        : lastAtsScore >= 60
          ? "Competitive — Polish Impact"
          : "Needs Core Role Alignment";
  const atsTierColorClass =
    lastAtsScore !== null && lastAtsScore >= 80
      ? "text-emerald-400"
      : lastAtsScore !== null && lastAtsScore >= 60
        ? "text-amber-400"
        : "text-rose-400";

  const latestRoadmap = Array.isArray(stats?.roadmapHistory) && stats.roadmapHistory.length > 0
    ? stats.roadmapHistory[0]
    : null;
  const roadmapWeeks: any[] = Array.isArray(latestRoadmap?.weeks) ? latestRoadmap.weeks : [];
  const totalWeeks = roadmapWeeks.length || 8;
  const completedWeeks = roadmapWeeks.filter((w) => Boolean(w?.completed)).length;
  const roadmapPct = latestRoadmap ? Math.round((completedWeeks / totalWeeks) * 100) : 0;
  const nextIncompleteWeek = roadmapWeeks.find((w) => !w?.completed);

  const interviewHistory: any[] = Array.isArray(stats?.interviewHistory) ? stats.interviewHistory : [];
  const latestInterview = interviewHistory.length > 0 ? interviewHistory[0] : null;
  const latestInterviewScore =
    latestInterview && typeof latestInterview.score === "number"
      ? Math.round(latestInterview.score)
      : null;

  const activeTargetRole: string | null =
    latestRoadmap?.target_role ||
    stats?.lastResumeAnalysis?.target_role ||
    stats?.lastResumeAnalysis?.analysis?.target_role ||
    null;

  const nextStepCta = lastAtsScore === null
    ? { label: "Scan Resume", to: "/dashboard/resume" }
    : !latestRoadmap
      ? { label: "Build 8-Week Roadmap", to: "/dashboard/roadmap" }
      : completedWeeks < totalWeeks
        ? { label: `Continue Week ${nextIncompleteWeek?.week || completedWeeks + 1}`, to: "/dashboard/roadmap" }
        : { label: "Start Mock Interview", to: "/dashboard/interview" };

  const recentLogs: any[] = Array.isArray(stats?.activityLog) ? stats.activityLog.slice(0, 4) : [];

  return (
    <div className="space-y-6 animate-fade-in">
      {statsError && !loading && !stats && (
        <div
          role="alert"
          className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/25 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2.5 text-xs text-rose-300">
            <AlertCircle size={16} className="shrink-0 text-rose-400" />
            <span>Unable to load live career telemetry right now. Your backend may still be waking up.</span>
          </div>
          <button
            type="button"
            onClick={handleRetryStats}
            className="btn btn-secondary btn-sm self-start sm:self-auto"
          >
            <RotateCcw size={13} /> Retry
          </button>
        </div>
      )}

      {/* ── Band 1: Contextual Hero Briefing ── */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-[#101C36] via-[#111936] to-[#171636] border border-white/[0.08] p-6 sm:p-7">
        <div
          className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full opacity-30 blur-3xl"
          style={{ background: "radial-gradient(circle, rgba(59,130,246,0.45), transparent 70%)" }}
        />
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-blue-400">
                Career Command Center
              </span>
              {activeTargetRole && (
                <>
                  <span className="w-1 h-1 rounded-full bg-slate-600" />
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium bg-blue-500/10 text-blue-300 border border-blue-500/25">
                    Target: {activeTargetRole}
                  </span>
                </>
              )}
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
              {greeting},{" "}
              <span className="bg-gradient-to-r from-blue-400 via-sky-300 to-indigo-300 bg-clip-text text-transparent">
                {displayName}
              </span>
            </h1>
            <p className="text-xs sm:text-sm text-slate-400 max-w-xl leading-relaxed">
              {lastAtsScore === null
                ? "Upload your resume to benchmark ATS fit, uncover targeted skill gaps, and unlock tailored mock interviews."
                : latestRoadmap
                  ? `You've completed ${completedWeeks} of ${totalWeeks} roadmap weeks${interviewHistory.length > 0 ? ` and ${interviewHistory.length} mock ${interviewHistory.length === 1 ? "interview" : "interviews"}` : ""}. Keep momentum steady.`
                  : "Your ATS baseline is ready. Turn your detected skill gaps into an 8-week execution plan or practice an interview."}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <div className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl bg-slate-950/60 border border-white/[0.08]">
              <div className="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-500/25 flex items-center justify-center text-amber-400">
                <Flame size={16} />
              </div>
              <div>
                <div className="text-sm font-bold text-slate-100 leading-tight">{streak} {streak === 1 ? "Day" : "Days"}</div>
                <div className="text-[10px] text-slate-400 uppercase tracking-wider">Streak</div>
              </div>
            </div>

            <Link to={nextStepCta.to} className="btn btn-primary no-underline">
              <span>{nextStepCta.label}</span>
              <ChevronRight size={16} />
            </Link>
          </div>
        </div>
      </div>

      {/* ── Band 2: 4 Live Pipeline KPI Cards ── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {loading ? (
          Array.from({ length: 4 }).map((_, idx) => (
            <div key={idx} className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] animate-pulse space-y-3">
              <div className="flex justify-between">
                <div className="h-3 w-24 bg-slate-800 rounded" />
                <div className="h-7 w-7 bg-slate-800 rounded-lg" />
              </div>
              <div className="h-7 w-20 bg-slate-800 rounded" />
              <div className="h-3 w-32 bg-slate-800/80 rounded" />
            </div>
          ))
        ) : (
          <>
            {/* Card 1: ATS Readiness */}
            <Link
              to="/dashboard/resume"
              className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-blue-500/40 hover:bg-[#131D35] transition-all no-underline block"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-400 group-hover:text-slate-300 transition-colors">
                  ATS Readiness
                </span>
                <div className="w-7 h-7 rounded-lg bg-blue-500/10 text-blue-400 flex items-center justify-center">
                  <FileText size={15} />
                </div>
              </div>
              {lastAtsScore !== null ? (
                <>
                  <div className="text-2xl font-bold font-display text-slate-100">
                    {lastAtsScore}
                    <span className="text-sm text-slate-400 font-normal">/100</span>
                  </div>
                  <p className={`text-[11px] mt-1.5 flex items-center gap-1 ${atsTierColorClass}`}>
                    <CheckCircle2 size={12} /> {atsTierLabel}
                  </p>
                </>
              ) : (
                <>
                  <div className="text-2xl font-bold font-display text-slate-500">—</div>
                  <p className="text-[11px] text-blue-400 group-hover:text-blue-300 mt-1.5 flex items-center gap-1">
                    Scan your resume <ArrowUpRight size={11} />
                  </p>
                </>
              )}
            </Link>

            {/* Card 2: Roadmap Mastery (Real completion) */}
            <Link
              to="/dashboard/roadmap"
              className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-purple-500/40 hover:bg-[#131D35] transition-all no-underline block"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-400 group-hover:text-slate-300 transition-colors">
                  Roadmap Mastery
                </span>
                <div className="w-7 h-7 rounded-lg bg-purple-500/10 text-purple-400 flex items-center justify-center">
                  <Map size={15} />
                </div>
              </div>
              {latestRoadmap ? (
                <>
                  <div className="flex items-baseline justify-between">
                    <div className="text-2xl font-bold font-display text-slate-100">
                      {completedWeeks}
                      <span className="text-sm text-slate-400 font-normal">/{totalWeeks} Wks</span>
                    </div>
                    <span className="text-[11px] font-mono text-purple-300">{roadmapPct}%</span>
                  </div>
                  <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden mt-2">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-purple-500 to-indigo-400 transition-all duration-300"
                      style={{ width: `${Math.max(roadmapPct, completedWeeks > 0 ? 8 : 0)}%` }}
                    />
                  </div>
                </>
              ) : (
                <>
                  <div className="text-2xl font-bold font-display text-slate-500">—</div>
                  <p className="text-[11px] text-purple-400 group-hover:text-purple-300 mt-1.5 flex items-center gap-1">
                    Generate 8-week plan <ArrowUpRight size={11} />
                  </p>
                </>
              )}
            </Link>

            {/* Card 3: Mock Interviews (Real session telemetry) */}
            <Link
              to="/dashboard/interview"
              className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-cyan-500/40 hover:bg-[#131D35] transition-all no-underline block"
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-400 group-hover:text-slate-300 transition-colors">
                  Mock Interviews
                </span>
                <div className="w-7 h-7 rounded-lg bg-cyan-500/10 text-cyan-400 flex items-center justify-center">
                  <Mic size={15} />
                </div>
              </div>
              {latestInterviewScore !== null ? (
                <>
                  <div className="text-2xl font-bold font-display text-slate-100">
                    {latestInterviewScore}
                    <span className="text-sm text-slate-400 font-normal">/100</span>
                  </div>
                  <p className="text-[11px] text-cyan-400 mt-1.5">
                    {interviewHistory.length} completed {interviewHistory.length === 1 ? "session" : "sessions"}
                  </p>
                </>
              ) : (
                <>
                  <div className="text-2xl font-bold font-display text-slate-500">0</div>
                  <p className="text-[11px] text-cyan-400 group-hover:text-cyan-300 mt-1.5 flex items-center gap-1">
                    Start simulation <ArrowUpRight size={11} />
                  </p>
                </>
              )}
            </Link>

            {/* Card 4: Execution Momentum */}
            <div className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08]">
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-medium text-slate-400">Today&apos;s Executions</span>
                <div className="w-7 h-7 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                  <Zap size={15} />
                </div>
              </div>
              <div className="text-2xl font-bold font-display text-slate-100">
                {todayActions}{" "}
                <span className="text-sm text-slate-400 font-normal">
                  {todayActions === 1 ? "Action" : "Actions"}
                </span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1.5">
                {weeklyTotal} total across past 7 days
              </p>
            </div>
          </>
        )}
      </div>

      {/* ── Band 3: Quotas & Activity Velocity Split ── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Daily Quotas & Cooldowns */}
        <div className="lg:col-span-5 p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="text-sm font-semibold text-slate-100">Daily Quotas &amp; Cooldowns</h3>
                <p className="text-[11px] text-slate-400 mt-0.5">Click any module to launch</p>
              </div>
              <div className="flex items-center gap-1.5">
                {stats?.rateLimitBypassed && (
                  <span
                    title="DEBUG=true in backend/.env bypasses HTTP 429 enforcement for local testing"
                    className="text-[10px] text-amber-300 font-mono px-2 py-0.5 rounded bg-amber-500/10 border border-amber-500/20"
                  >
                    Dev Bypass
                  </span>
                )}
                <span className="text-[10px] text-slate-400 font-mono px-2 py-0.5 rounded bg-slate-900 border border-white/[0.06]">
                  24H Window
                </span>
              </div>
            </div>

            <div className="space-y-3.5">
              {FEATURE_LIMITS.map((item) => {
                const Icon = item.icon;
                const limit = dailyLimits[item.key] ?? item.defaultLimit;
                const used = usageToday[item.key] || 0;
                const cooldownText = formatCooldown(gapBlocks[item.key]);
                const pct = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
                const isExhausted = Boolean(cooldownText) || used >= limit;

                return (
                  <Link
                    key={item.key}
                    to={item.href}
                    className="group block p-2.5 -mx-2.5 rounded-xl hover:bg-white/[0.03] transition-colors no-underline"
                  >
                    <div className="flex items-center justify-between text-xs mb-1.5">
                      <span className="flex items-center gap-2 text-slate-200 font-medium group-hover:text-white transition-colors">
                        <Icon size={13} style={{ color: item.color }} />
                        <span>{item.label}</span>
                      </span>
                      <div className="flex items-center gap-2">
                        {cooldownText ? (
                          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
                            <Clock size={10} /> {cooldownText}
                          </span>
                        ) : (
                          <span className={`font-mono text-[11px] ${isExhausted ? "text-amber-400" : "text-slate-400"}`}>
                            {used} / {limit}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="h-1.5 w-full bg-slate-800/90 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-300"
                        style={{
                          width: `${pct}%`,
                          backgroundColor: isExhausted ? "#f59e0b" : item.color,
                        }}
                      />
                    </div>
                  </Link>
                );
              })}
            </div>
          </div>

          <div className="mt-5 pt-4 border-t border-white/[0.06] text-[11px] text-slate-400 leading-relaxed">
            Market ({dailyLimits.market ?? 1}/day) &amp; LinkedIn ({dailyLimits.linkedin ?? 1}/day) reset daily at 00:00 UTC. Resume ({stats?.gapBlockDays?.resume ?? 5}d), Roadmap ({stats?.gapBlockDays?.roadmap ?? 5}d), and Mock Interview ({stats?.gapBlockDays?.interview ?? 5}d) include multi-day cooldowns.
          </div>
        </div>

        {/* Activity Velocity + Recent Runs */}
        <div className="lg:col-span-7 p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] flex flex-col justify-between">
          <div>
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
              <div>
                <h3 className="text-sm font-semibold text-slate-100">
                  {chartRange === "7d" ? "7-Day Activity Velocity" : "4-Week Activity Velocity"}
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  {periodTotal} {periodTotal === 1 ? "interaction" : "interactions"} across career modules
                </p>
              </div>

              <div className="inline-flex p-1 rounded-lg bg-slate-900 border border-white/[0.08] self-start sm:self-auto">
                <button
                  type="button"
                  onClick={() => setChartRange("7d")}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors ${
                    chartRange === "7d"
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  7 Days
                </button>
                <button
                  type="button"
                  onClick={() => setChartRange("4w")}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-semibold transition-colors ${
                    chartRange === "4w"
                      ? "bg-blue-600 text-white shadow-sm"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  4 Weeks
                </button>
              </div>
            </div>

            {loading ? (
              <div className="h-52 w-full rounded-xl bg-slate-900/50 animate-pulse" />
            ) : (
              <div className="h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={activeChartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                    <defs>
                      <linearGradient id="velocityBarPeak" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#60A5FA" stopOpacity={1} />
                        <stop offset="100%" stopColor="#2563EB" stopOpacity={0.85} />
                      </linearGradient>
                      <linearGradient id="velocityBarActive" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#3B82F6" stopOpacity={0.85} />
                        <stop offset="100%" stopColor="#1D4ED8" stopOpacity={0.45} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      dataKey={chartRange === "7d" ? "day" : "week"}
                      stroke="#64748b"
                      fontSize={11}
                      tickLine={false}
                      axisLine={false}
                    />
                    <YAxis
                      stroke="#64748b"
                      fontSize={11}
                      tickLine={false}
                      axisLine={false}
                      allowDecimals={false}
                    />
                    <Tooltip
                      content={<CustomVelocityTooltip />}
                      cursor={{ fill: "rgba(59, 130, 246, 0.08)", radius: 6 }}
                    />
                    <Bar dataKey="actions" radius={[6, 6, 0, 0]} maxBarSize={44}>
                      {activeChartData.map((entry: ActivityPoint, index: number) => {
                        const isLatest = index === activeChartData.length - 1;
                        const hasActions = (Number(entry.actions) || 0) > 0;
                        return (
                          <Cell
                            key={`cell-${index}`}
                            fill={
                              isLatest
                                ? "url(#velocityBarPeak)"
                                : hasActions
                                  ? "url(#velocityBarActive)"
                                  : "rgba(148, 163, 184, 0.14)"
                            }
                          />
                        );
                      })}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Recent Activity Strip */}
          <div className="mt-5 pt-4 border-t border-white/[0.06]">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
              Recent Activity
            </div>
            {recentLogs.length > 0 ? (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {recentLogs.map((log, i) => (
                  <div
                    key={`${log.label || "log"}-${log.time || i}-${i}`}
                    className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-slate-900/70 border border-white/[0.05] text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className="w-2 h-2 rounded-full shrink-0"
                        style={{ backgroundColor: log.color || "#3b82f6" }}
                      />
                      <span className="text-slate-200 truncate">{log.label}</span>
                    </div>
                    <span className="text-[10px] font-mono text-slate-500 shrink-0">
                      {formatRelativeTime(log.time)}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No agent executions logged yet. Start a scan, roadmap, or mock interview to build momentum.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
