import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  FileText,
  Map,
  TrendingUp,
  Share2,
  Mic,
  Flame,
  Zap,
  Target,
  Sparkles,
  ArrowUpRight,
  ShieldCheck,
  CheckCircle2,
  Clock,
} from "lucide-react";
import { getUserStats } from "@/services/user";
import { useAuth } from "@/context/AuthContext";
import { formatDisplayName } from "@/utils/formatName";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";

const FEATURE_LIMITS = [
  { key: "resume", label: "Resume Scans", defaultLimit: 1, icon: FileText, color: "#3b82f6", href: "/dashboard/resume" },
  { key: "roadmap", label: "Career Roadmaps", defaultLimit: 1, icon: Map, color: "#8b5cf6", href: "/dashboard/roadmap" },
  { key: "market", label: "Market Trends", defaultLimit: 2, icon: TrendingUp, color: "#10b981", href: "/dashboard/market" },
  { key: "linkedin", label: "LinkedIn Strategies", defaultLimit: 2, icon: Share2, color: "#6366f1", href: "/dashboard/linkedin" },
  { key: "interview", label: "Mock Interviews", defaultLimit: 1, icon: Mic, color: "#06b6d4", href: "/dashboard/interview" },
];

export default function OverviewPage() {
  const { user } = useAuth();
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getUserStats()
      .then((data) => {
        setStats(data);
      })
      .catch((err) => {
        console.error("Failed to load user stats:", err);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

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
  const weeklyData = stats?.weeklyActivity || [
    { day: "Mon", actions: 2 },
    { day: "Tue", actions: 4 },
    { day: "Wed", actions: 1 },
    { day: "Thu", actions: 5 },
    { day: "Fri", actions: 3 },
    { day: "Sat", actions: 2 },
    { day: "Sun", actions: todayActions },
  ];

  const rawAts = stats?.lastResumeAnalysis?.analysis?.ats_score ?? stats?.lastResumeAnalysis?.ats_score;
  const hasAtsScore = typeof rawAts === "number" && !isNaN(rawAts);
  const lastAtsScore = hasAtsScore ? Math.round(rawAts) : null;

  return (
    <div className="space-y-8 animate-fade-in">
      {/* ── Top Header Banner ── */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-blue-900/30 via-indigo-900/20 to-purple-900/10 border border-white/[0.08] p-6 sm:p-8">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-blue-400">Personalized Workspace</span>
              <span className="w-1.5 h-1.5 rounded-full bg-blue-500" />
              <span className="text-xs text-slate-400">AI Career OS</span>
            </div>
            <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
              {greeting}, <span className="bg-gradient-to-r from-blue-400 to-indigo-300 bg-clip-text text-transparent">{displayName}</span>
            </h1>
            <p className="text-xs sm:text-sm text-slate-400 mt-1 max-w-xl">
              Your career pipeline is primed. Review your ATS score, execute your 8-week syllabus, and prepare for high-impact roles.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-slate-900/80 border border-white/[0.08]">
              <div className="w-8 h-8 rounded-lg bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
                <Flame size={16} />
              </div>
              <div>
                <div className="text-sm font-bold text-slate-100">{streak} Days</div>
                <div className="text-[10px] text-slate-400 uppercase tracking-wide">Active Streak</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ── 4 Key Metric Cards ── */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08]">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-400">ATS Readiness</span>
            <div className="w-7 h-7 rounded-lg bg-blue-500/10 text-blue-400 flex items-center justify-center">
              <FileText size={15} />
            </div>
          </div>
          {lastAtsScore !== null ? (
            <>
              <div className="text-2xl font-bold font-display text-slate-100">{lastAtsScore}<span className="text-sm text-slate-400 font-normal">/100</span></div>
              <p className="text-[11px] text-emerald-400 mt-1 flex items-center gap-1">
                <CheckCircle2 size={12} /> Target tier aligned
              </p>
            </>
          ) : (
            <>
              <div className="text-2xl font-bold font-display text-slate-400">—</div>
              <Link to="/dashboard/resume" className="text-[11px] text-blue-400 hover:text-blue-300 mt-1 flex items-center gap-1 transition-colors">
                Run your first scan <ArrowUpRight size={11} />
              </Link>
            </>
          )}
        </div>

        <div className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08]">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-400">Roadmap Progress</span>
            <div className="w-7 h-7 rounded-lg bg-purple-500/10 text-purple-400 flex items-center justify-center">
              <Map size={15} />
            </div>
          </div>
          <div className="text-2xl font-bold font-display text-slate-100">8 <span className="text-sm text-slate-400 font-normal">Weeks</span></div>
          <p className="text-[11px] text-slate-400 mt-1">Full curriculum available</p>
        </div>

        <div className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08]">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-400">Today's Executions</span>
            <div className="w-7 h-7 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
              <Zap size={15} />
            </div>
          </div>
          <div className="text-2xl font-bold font-display text-slate-100">{todayActions} <span className="text-sm text-slate-400 font-normal">Actions</span></div>
          <p className="text-[11px] text-slate-400 mt-1">Multi-agent queries today</p>
        </div>

        <div className="p-5 rounded-xl bg-[#0F172A] border border-white/[0.08]">
          <div className="flex items-center justify-between mb-3">
            <span className="text-xs font-medium text-slate-400">Security & Privacy</span>
            <div className="w-7 h-7 rounded-lg bg-indigo-500/10 text-indigo-400 flex items-center justify-center">
              <ShieldCheck size={15} />
            </div>
          </div>
          <div className="text-2xl font-bold font-display text-slate-100">100%</div>
          <p className="text-[11px] text-emerald-400 mt-1">Zero third-party model leaks</p>
        </div>
      </div>

      {/* ── Middle Row: Daily Quota & Weekly Activity Chart ── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Daily Quotas */}
        <div className="lg:col-span-1 p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-200">Daily Quotas & Limits</h3>
              <span className="text-[10px] text-slate-400 font-mono">24H Window</span>
            </div>
            <div className="space-y-4">
              {FEATURE_LIMITS.map((item) => {
                const limit = dailyLimits[item.key] ?? item.defaultLimit;
                const used = usageToday[item.key] || 0;
                const pct = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
                return (
                  <div key={item.key} className="space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-300 font-medium">{item.label}</span>
                      <span className="text-slate-400 font-mono text-[11px]">
                        {used} / {limit}
                      </span>
                    </div>
                    <div className="h-1.5 w-full bg-slate-800 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full transition-all duration-300"
                        style={{
                          width: `${pct}%`,
                          backgroundColor: item.color,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="mt-6 pt-4 border-t border-white/[0.06] text-[11px] text-slate-500">
            Limits refresh automatically at 00:00 UTC to maintain optimal AI inference speed.
          </div>
        </div>

        {/* Weekly Activity Chart */}
        <div className="lg:col-span-2 p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08]">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h3 className="text-sm font-semibold text-slate-200">7-Day Activity Velocity</h3>
              <p className="text-xs text-slate-400">Total prompts & agent interactions across your career modules</p>
            </div>
          </div>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="day" stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0B0F19",
                    border: "1px solid rgba(255,255,255,0.1)",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  cursor={{ fill: "rgba(255,255,255,0.03)" }}
                />
                <Bar dataKey="actions" radius={[4, 4, 0, 0]}>
                  {weeklyData.map((_entry: any, index: number) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={index === weeklyData.length - 1 ? "#3b82f6" : "#475569"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* ── Quick Launch Modules ── */}
      <div>
        <h3 className="text-sm font-semibold text-slate-200 mb-4">Core Career Intelligence Modules</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Link
            to="/dashboard/resume"
            className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-blue-500/40 transition-all duration-200 no-underline"
          >
            <div className="flex items-center justify-between mb-3">
              <div className="w-10 h-10 rounded-lg bg-blue-500/10 text-blue-400 flex items-center justify-center">
                <FileText size={18} />
              </div>
              <ArrowUpRight size={16} className="text-slate-500 group-hover:text-blue-400 transition-colors" />
            </div>
            <h4 className="text-sm font-semibold text-slate-100 mb-1">Resume ATS Scanner</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Upload PDF resumes, score against ATS parsers, and get XYZ bullet improvements.
            </p>
          </Link>

          <Link
            to="/dashboard/roadmap"
            className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-purple-500/40 transition-all duration-200 no-underline"
          >
            <div className="flex items-center justify-between mb-3">
              <div className="w-10 h-10 rounded-lg bg-purple-500/10 text-purple-400 flex items-center justify-center">
                <Map size={18} />
              </div>
              <ArrowUpRight size={16} className="text-slate-500 group-hover:text-purple-400 transition-colors" />
            </div>
            <h4 className="text-sm font-semibold text-slate-100 mb-1">Dynamic 8-Week Roadmap</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Structured study plan with week completion checkoffs and curated resource links.
            </p>
          </Link>

          <Link
            to="/dashboard/market"
            className="group p-5 rounded-xl bg-[#0F172A] border border-white/[0.08] hover:border-emerald-500/40 transition-all duration-200 no-underline"
          >
            <div className="flex items-center justify-between mb-3">
              <div className="w-10 h-10 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                <TrendingUp size={18} />
              </div>
              <ArrowUpRight size={16} className="text-slate-500 group-hover:text-emerald-400 transition-colors" />
            </div>
            <h4 className="text-sm font-semibold text-slate-100 mb-1">Real-Time Market Trends</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Salary percentiles, high-demand skills frequency, and target hiring companies.
            </p>
          </Link>
        </div>
      </div>
    </div>
  );
}
