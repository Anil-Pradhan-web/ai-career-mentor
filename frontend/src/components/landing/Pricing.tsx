import React, { useState } from "react";
import { Check, ArrowRight } from "lucide-react";
import { toast } from "react-hot-toast";
import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";

type CurrencyCode = "INR" | "USD";

function getDefaultCurrency(): CurrencyCode {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
    if (tz.includes("Kolkata") || tz.includes("Calcutta")) {
      return "INR";
    }
  } catch {
    // Fallback cleanly when Intl timezone is unavailable
  }
  return "USD";
}

const STARTER_FEATURES = [
  "ATS Resume Diagnostic & XYZ Rewrites (1 scan every 5 days)",
  "Personalized 8-Week Career Roadmap (1 roadmap every 5 days)",
  "AI Mock Interview with Voice Audio & Code IDE (1 session every 7 days)",
  "Live Market & Salary Trends via Web Search (1 search / day)",
  "LinkedIn Headlines, Bio & Outreach DMs (1 strategy / day)",
  "No credit card required",
];

const PRO_FEATURES = [
  "Removes 5-day & 7-day cooldown locks across Resume, Roadmap & Mock Interview",
  "Up to 5 AI Mock Interviews / day (Full 6-Round Loops & Topic Focus Drills)",
  "Up to 5 Resume ATS Scans & 5 Career Roadmaps / day",
  "Up to 10 Live Market & Salary Searches / day (Tavily + Serper)",
  "Up to 10 LinkedIn Profile & Outreach Strategies / day",
  "Full Q-by-Q Gold-Standard Answers & multi-provider failover",
];

export default function Pricing() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();
  const [currency, setCurrency] = useState<CurrencyCode>(getDefaultCurrency);

  const handleStarterAction = () => {
    navigate(isAuthenticated ? "/dashboard" : "/register");
  };

  const handleProAction = () => {
    toast(
      "Pro plan checkout is rolling out soon. Start with the Free tier today—daily Pro unlocks will connect directly to your account.",
      {
        icon: "⚡",
        duration: 4500,
        style: {
          background: "#0F172A",
          color: "#F8FAFC",
          border: "1px solid rgba(59, 130, 246, 0.3)",
          borderRadius: "12px",
          fontSize: "13px",
        },
      }
    );
  };

  const starterPrice = currency === "INR" ? "₹0" : "$0";
  const proPrice = currency === "INR" ? "₹399" : "$9";
  const proCrossPriceNote =
    currency === "INR"
      ? "Global pricing: $9 / month"
      : "India pricing: ₹399 / month";

  return (
    <section id="pricing" className="py-20 sm:py-28 px-4 sm:px-6 bg-[#080C14]">
      <div className="max-w-5xl mx-auto">
        {/* Header & Currency Switcher */}
        <div className="text-center mb-12 max-w-2xl mx-auto">
          <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-100 tracking-tight mb-3">
            Simple, Honest Plans
          </h2>
          <p className="text-sm sm:text-base text-slate-400 leading-relaxed">
            Try every workspace for free with starter cooldowns, or upgrade for daily mock loops and higher research quotas.
          </p>

          <div
            role="group"
            aria-label="Select pricing currency"
            className="inline-flex items-center gap-1 p-1 rounded-xl bg-slate-900 border border-slate-800 mt-6"
          >
            <button
              type="button"
              aria-pressed={currency === "INR"}
              onClick={() => setCurrency("INR")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500/60 ${
                currency === "INR"
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              ₹ INR (India)
            </button>
            <button
              type="button"
              aria-pressed={currency === "USD"}
              onClick={() => setCurrency("USD")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500/60 ${
                currency === "USD"
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              $ USD (Global)
            </button>
          </div>
        </div>

        {/* 2-Tier Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto mb-10">
          {/* Starter Tier */}
          <div className="p-7 sm:p-8 rounded-2xl bg-[#0B0F19] border border-slate-800 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Starter
                </span>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                  Free
                </span>
              </div>

              <div className="flex items-baseline gap-1.5 mb-2">
                <span className="text-3xl sm:text-4xl font-bold text-slate-100">
                  {starterPrice}
                </span>
                <span className="text-slate-400 text-xs">/ forever</span>
              </div>
              <p className="text-[11px] text-slate-500 mb-3">
                No credit card required
              </p>

              <p className="text-xs text-slate-400 leading-relaxed mb-6">
                Test all 5 AI career workspaces with built-in starter cooldowns to establish your baseline.
              </p>

              <div className="space-y-2.5 pt-5 border-t border-slate-800/80 mb-6 text-xs text-slate-300">
                {STARTER_FEATURES.map((feature) => (
                  <div key={feature} className="flex items-start gap-2.5">
                    <Check size={14} className="text-emerald-400 shrink-0 mt-0.5" />
                    <span>{feature}</span>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="button"
              onClick={handleStarterAction}
              className="w-full py-2.5 px-4 rounded-xl font-semibold text-xs text-slate-200 bg-slate-800 hover:bg-slate-700 transition-colors border border-slate-700 flex items-center justify-center gap-1.5"
            >
              <span>{isAuthenticated ? "Open Dashboard" : "Get Started Free"}</span>
              <ArrowRight size={13} />
            </button>
          </div>

          {/* Pro Tier */}
          <div className="p-7 sm:p-8 rounded-2xl bg-[#0B0F19] border border-blue-500/40 flex flex-col justify-between relative shadow-lg shadow-blue-500/5">
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-blue-400">
                  Pro
                </span>
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-blue-500/10 text-blue-300 border border-blue-500/20">
                  Preview
                </span>
              </div>

              <div className="flex items-baseline gap-1.5 mb-2">
                <span className="text-3xl sm:text-4xl font-bold text-slate-100">
                  {proPrice}
                </span>
                <span className="text-slate-400 text-xs">/ month</span>
              </div>
              <p className="text-[11px] text-slate-400 mb-3">
                {proCrossPriceNote}
              </p>

              <p className="text-xs text-slate-400 leading-relaxed mb-6">
                For active job switchers who want daily interview loops and higher research quotas without 5–7 day waits.
              </p>

              <div className="space-y-2.5 pt-5 border-t border-slate-800/80 mb-6 text-xs text-slate-300">
                {PRO_FEATURES.map((feature) => (
                  <div key={feature} className="flex items-start gap-2.5">
                    <Check size={14} className="text-blue-400 shrink-0 mt-0.5" />
                    <span>{feature}</span>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="button"
              onClick={handleProAction}
              className="w-full py-2.5 px-4 rounded-xl font-semibold text-xs text-white bg-blue-600 hover:bg-blue-500 transition-colors flex items-center justify-center gap-1.5 shadow-md shadow-blue-600/20"
            >
              <span>Join Pro Preview</span>
              <ArrowRight size={13} />
            </button>
          </div>
        </div>

        {/* Footer Note */}
        <p className="text-center text-xs text-slate-400">
          Starter quotas are enforced per account in production · Daily resets occur at 00:00 UTC
        </p>
      </div>
    </section>
  );
}
