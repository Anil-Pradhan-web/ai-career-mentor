import React, { useState, useEffect } from "react";
import { TrendingUp, Loader2, History, Search, AlertCircle } from "lucide-react";
import { toast } from "react-hot-toast";
import {
  getMarketConfig,
  getMarketHistory,
  getMarketTrends,
  deleteMarketHistory,
  getUserStats,
} from "@/services/api";
import MarketAnalysisPanel from "@/components/MarketAnalysisPanel";
import MarketHistory from "@/components/MarketHistory";
import type { MarketHistoryItem, MarketTrends } from "@/types";

function normaliseTrends(raw: any, fallbackRole: string, fallbackLocation: string): MarketTrends {
  const rawSalary = raw.salary_range;
  const salary_range =
    rawSalary && typeof rawSalary === "object"
      ? rawSalary
      : { min: null, max: null, currency: null, formatted: typeof rawSalary === "string" && rawSalary ? rawSalary : "Live salary data unavailable" };

  const hiring_companies: any[] =
    Array.isArray(raw.hiring_companies) && raw.hiring_companies.length > 0
      ? raw.hiring_companies
      : Array.isArray(raw.company_hiring_stats)
      ? raw.company_hiring_stats
      : [];

  const top_skills_freq: any[] =
    Array.isArray(raw.top_skills_freq) && raw.top_skills_freq.length > 0
      ? raw.top_skills_freq
      : Array.isArray(raw.top_skills)
      ? raw.top_skills.map((s: any) => ({ skill: s.skill ?? s, frequency: typeof s.frequency === "number" ? s.frequency : undefined }))
      : [];

  return {
    role: raw.role || fallbackRole,
    location: raw.location || fallbackLocation,
    seniority: raw.seniority ?? undefined,
    market_trend: raw.market_trend || "Stable Demand",
    salary_range,
    hiring_volume: raw.hiring_volume ?? undefined,
    summary: raw.summary ?? undefined,
    hiring_companies,
    historical_salary: raw.historical_salary || [],
    historical_hiring: raw.historical_hiring || [],
    company_hiring_stats: hiring_companies,
    top_skills_freq,
    sources: raw.sources || [],
    is_live: raw.is_live ?? false,
    data_source: raw.data_source ?? undefined,
    provider: raw.provider ?? undefined,
    negotiation_tactics: raw.negotiation_tactics ?? undefined,
    emerging_signals: Array.isArray(raw.emerging_signals) ? raw.emerging_signals : [],
  };
}

export default function MarketPage() {
  const [role, setRole] = useState("Software Engineer");
  const [location, setLocation] = useState("Bangalore, INDIA");
  const [seniority, setSeniority] = useState("Mid");
  const [trends, setTrends] = useState<MarketTrends | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [config, setConfig] = useState<any>(null);
  const [resumeRole, setResumeRole] = useState<string | null>(null);
  const [history, setHistory] = useState<MarketHistoryItem[]>([]);
  const [showHistory, setShowHistory] = useState(false);

  const applySavedSeniority = (item: MarketHistoryItem) => {
    const savedSeniority = String((item.analysis as any)?.seniority || "").toLowerCase();
    if (savedSeniority === "junior" || savedSeniority === "intern") setSeniority("Junior");
    else if (savedSeniority === "senior") setSeniority("Senior");
    else if (savedSeniority === "mid" || savedSeniority === "middle") setSeniority("Mid");
  };

  useEffect(() => {
    let cancelled = false;

    Promise.allSettled([getMarketConfig(), getUserStats(), getMarketHistory(8)]).then(
      ([cfgRes, statsRes, histRes]) => {
        if (cancelled) return;

        const foundResumeRole =
          statsRes.status === "fulfilled"
            ? statsRes.value?.lastResumeAnalysis?.target_role || statsRes.value?.lastResumeAnalysis?.analysis?.target_role
            : null;
        if (foundResumeRole) setResumeRole(foundResumeRole);

        const cfg = cfgRes.status === "fulfilled" ? cfgRes.value : null;
        if (cfg) setConfig(cfg);

        const histData = histRes.status === "fulfilled" && Array.isArray(histRes.value) ? histRes.value : [];
        setHistory(histData);

        if (histData.length > 0) {
          const latest = histData[0];
          setRole(latest.target_role);
          setLocation(latest.location);
          applySavedSeniority(latest);
          setTrends(normaliseTrends(latest.analysis, latest.target_role, latest.location));
          setStatus("done");
          return;
        }

        if (foundResumeRole) {
          setRole(foundResumeRole);
        } else if (cfg?.roles?.length) {
          setRole(cfg.roles[0]);
        }
        if (cfg?.locations?.length) {
          setLocation(cfg.locations[0]);
        }
      }
    );

    return () => {
      cancelled = true;
    };
  }, []);

  const refreshHistory = async () => {
    try {
      const data = await getMarketHistory(8);
      if (Array.isArray(data)) setHistory(data);
    } catch {
      // quiet fallback
    }
  };

  const handleSearch = async () => {
    setStatus("loading");
    setErrorMessage(null);
    try {
      const data = await getMarketTrends(role, location, undefined, seniority);
      setTrends(normaliseTrends(data, role, location));
      setStatus("done");
      toast.success("Market intelligence fetched!");
      window.dispatchEvent(new Event("rateLimitUpdated"));
      refreshHistory();
    } catch (err: any) {
      const detail = err?.response?.data?.detail;
      const msg = (typeof detail === "string" && detail) || err?.message || "Failed to fetch market data";
      setErrorMessage(msg);
      setStatus("error");
      if (err?.response?.status !== 429) {
        toast.error(msg);
      }
    }
  };

  const openHistoryItem = (item: MarketHistoryItem) => {
    setRole(item.target_role);
    setLocation(item.location);
    applySavedSeniority(item);
    setTrends(normaliseTrends(item.analysis, item.target_role, item.location));
    setErrorMessage(null);
    setStatus("done");
    setShowHistory(false);
  };

  const handleDeleteHistory = async (id: string) => {
    try {
      await deleteMarketHistory(id);
      setHistory((prev) => prev.filter((item) => item.id !== id));
      toast.success("Item removed");
    } catch {
      toast.error("Delete failed");
    }
  };

  const availableRoles: string[] = config?.roles || [
    "Software Engineer",
    "Frontend Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Machine Learning Engineer",
    "DevOps Engineer",
  ];
  const availableLocations: string[] = config?.locations || [
    "Bangalore, INDIA",
    "Hyderabad, INDIA",
    "San Francisco, US",
    "New York, US",
    "London, UK",
    "Remote Global",
  ];

  return (
    <div className="max-w-6xl mx-auto space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-2 text-emerald-400 text-xs font-semibold uppercase tracking-wider">
            <TrendingUp size={15} />
            <span>Market Telemetry</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
            Real-Time Market Trends
          </h1>
          <p className="mt-1 text-slate-400 text-xs sm:text-sm max-w-xl leading-relaxed">
            Live compensation benchmarks, hiring velocity indices, and required competencies fetched directly from active job distributions.
          </p>
        </div>

        {history.length > 0 && (
          <button
            type="button"
            onClick={() => setShowHistory(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 border border-white/[0.08] hover:border-white/[0.15] text-slate-300 text-xs font-medium transition-colors self-start"
          >
            <History size={14} /> History ({history.length})
          </button>
        )}
      </div>

      {/* Query Bar */}
      <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label htmlFor="market-role-select" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Engineering Domain
            </label>
            <select
              id="market-role-select"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
            >
              {role && !availableRoles.includes(role) && (
                <option value={role}>
                  {role}{resumeRole === role ? " (From Resume)" : ""}
                </option>
              )}
              {availableRoles.map((r: string) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="market-location-select" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Geographic Region
            </label>
            <select
              id="market-location-select"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
            >
              {location && !availableLocations.includes(location) && (
                <option value={location}>{location}</option>
              )}
              {availableLocations.map((loc: string) => (
                <option key={loc} value={loc}>
                  {loc}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="market-seniority-select" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Seniority Tier
            </label>
            <select
              id="market-seniority-select"
              value={seniority}
              onChange={(e) => setSeniority(e.target.value)}
              className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
            >
              <option value="Junior">Entry / Junior (0-2 YOE)</option>
              <option value="Mid">Mid-Level (2-5 YOE)</option>
              <option value="Senior">Senior / Staff (5+ YOE)</option>
            </select>
          </div>
        </div>

        <button
          type="button"
          onClick={handleSearch}
          disabled={status === "loading"}
          className="w-full sm:w-auto px-6 py-3 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-semibold text-xs transition-all shadow-lg shadow-emerald-600/25 flex items-center justify-center gap-2 disabled:opacity-50"
        >
          {status === "loading" ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Scanning Market Distributions...</span>
            </>
          ) : (
            <>
              <Search className="w-4 h-4" />
              <span>Fetch Live Market Telemetry</span>
            </>
          )}
        </button>

        {status === "error" && errorMessage && (
          <div role="alert" className="flex items-center gap-2.5 p-3 rounded-xl bg-rose-500/10 border border-rose-500/25 text-rose-300 text-xs">
            <AlertCircle size={15} className="shrink-0 text-rose-400" />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>

      {/* Results Panel */}
      {trends && (
        <div className="pt-2">
          <MarketAnalysisPanel data={trends} role={role} />
        </div>
      )}

      {/* History Modal */}
      {showHistory && (
        <MarketHistory
          history={history}
          onSelect={openHistoryItem}
          onDelete={handleDeleteHistory}
          onClose={() => setShowHistory(false)}
        />
      )}
    </div>
  );
}
