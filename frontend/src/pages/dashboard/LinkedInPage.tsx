import React, { useState, useEffect } from "react";
import { Share2, Sparkles, Loader2 } from "lucide-react";
import { optimizeLinkedin, getMarketConfig, getUserStats } from "@/services/api";
import LinkedInPanel from "@/components/LinkedInPanel";
import { LinkedInStrategy } from "@/types";
import { toast } from "react-hot-toast";

export default function LinkedInPage() {
  const [config, setConfig] = useState<any>(null);
  const [cachedState] = useState<{ role?: string; strategy?: LinkedInStrategy } | null>(() => {
    try {
      const raw = sessionStorage.getItem("latest_linkedin_strategy");
      if (!raw) return null;
      return JSON.parse(raw);
    } catch {
      return null;
    }
  });
  const [role, setRole] = useState(() => cachedState?.role || "Software Engineer");
  const [resumeRole, setResumeRole] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [strategy, setStrategy] = useState<LinkedInStrategy | null>(() => cachedState?.strategy || null);

  useEffect(() => {
    let cancelled = false;
    const hasCachedSelection = Boolean(cachedState?.strategy && cachedState?.role);

    Promise.allSettled([getMarketConfig(), getUserStats()]).then(([cfgRes, statsRes]) => {
      if (cancelled) return;
      const target =
        statsRes.status === "fulfilled"
          ? statsRes.value?.lastResumeAnalysis?.target_role || statsRes.value?.lastResumeAnalysis?.analysis?.target_role
          : null;

      if (cfgRes.status === "fulfilled" && cfgRes.value) {
        setConfig(cfgRes.value);
        if (!hasCachedSelection && !target && cfgRes.value.roles?.length) {
          setRole(cfgRes.value.roles[0]);
        }
      }

      if (target) {
        setResumeRole(target);
        if (!hasCachedSelection) {
          setRole(target);
        }
      }
    });

    return () => {
      cancelled = true;
    };
  }, [cachedState]);

  const handleOptimize = async () => {
    if (!role) return toast.error("Please select a target role");
    setLoading(true);
    try {
      const data = await optimizeLinkedin(role);
      const nextStrategy = data.strategy || data;
      setStrategy(nextStrategy);
      try {
        sessionStorage.setItem("latest_linkedin_strategy", JSON.stringify({ role, strategy: nextStrategy }));
      } catch {
        // ignore storage errors
      }
      window.dispatchEvent(new Event("rateLimitUpdated"));
      toast.success("LinkedIn Strategy Generated!");
    } catch (err: any) {
      if (err?.response?.status !== 429) {
        const detail = err?.response?.data?.detail;
        toast.error((typeof detail === "string" && detail) || err?.message || "Optimization failed");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-5xl mx-auto space-y-8 animate-fade-in">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 mb-2 text-indigo-400 text-xs font-semibold uppercase tracking-wider">
          <Share2 size={15} />
          <span>Brand Architecture</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
          LinkedIn Profile Optimizer
        </h1>
        <p className="mt-1 text-slate-400 text-xs sm:text-sm max-w-xl leading-relaxed">
          Transform your public profile into a high-converting recruiter magnet with targeted headlines, STAR narratives, and personalized outreach scripts.
        </p>
      </div>

      {/* Generator Form */}
      <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] space-y-5">
        {resumeRole && (
          <div className="flex items-center gap-2.5 p-3 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs">
            <Sparkles size={14} className="shrink-0" />
            <span>Target role pre-filled from your latest resume audit: <strong>{resumeRole}</strong></span>
          </div>
        )}

        <div>
          <label htmlFor="linkedin-role-select" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
            Target Career Title
          </label>
          <select
            id="linkedin-role-select"
            value={role}
            onChange={(e) => setRole(e.target.value)}
            className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-indigo-500"
          >
            {role && config?.roles && !config.roles.includes(role) && (
              <option value={role}>{role}{resumeRole === role ? " (From Resume)" : ""}</option>
            )}
            {(config?.roles || [
              "Software Engineer",
              "Frontend Developer",
              "Backend Developer",
              "Full Stack Developer",
              "Machine Learning Engineer",
              "DevOps Engineer",
            ]).map((r: string) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          onClick={handleOptimize}
          disabled={loading}
          className="w-full sm:w-auto px-6 py-3 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 text-white font-semibold text-xs transition-all shadow-lg shadow-blue-600/25 flex items-center justify-center gap-2 disabled:opacity-50"
        >
          {loading ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Generating Targeted Strategy...</span>
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>Generate LinkedIn Strategy</span>
            </>
          )}
        </button>
      </div>

      {/* Strategy Panel View */}
      {strategy && (
        <div className="pt-2">
          <LinkedInPanel strategy={strategy} />
        </div>
      )}
    </div>
  );
}
