import React, { useEffect, useRef, useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { FileText, Zap, Play, Map } from "lucide-react";
import UploadResumeCard from "@/components/UploadResumeCard";
import ResumeAnalysisPanel from "@/components/ResumeAnalysisPanel";
import { ResumeAnalysis } from "@/types";
import { getUserStats } from "@/services/user";
import type { DashboardOutletContext } from "@/components/layout/DashboardLayout";

export default function ResumePage() {
  const navigate = useNavigate();
  const outletCtx = useOutletContext<DashboardOutletContext | undefined>();
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null);
  const [analyzedFilename, setAnalyzedFilename] = useState<string>("");
  const [isHydratedSaved, setIsHydratedSaved] = useState(false);
  const userUploadedRef = useRef(false);
  const scrollTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (scrollTimerRef.current !== null) {
        window.clearTimeout(scrollTimerRef.current);
      }
    };
  }, []);

  useEffect(() => {
    if (userUploadedRef.current) return;
    const applySaved = (data: any) => {
      if (userUploadedRef.current) return;
      const saved = data?.lastResumeAnalysis?.analysis ?? data?.lastResumeAnalysis;
      if (saved && typeof saved === "object" && Object.keys(saved).length > 0) {
        setAnalysis(saved as ResumeAnalysis);
        setAnalyzedFilename(data?.lastResumeFilename || "Latest Saved Resume");
        setIsHydratedSaved(true);
      }
    };

    if (outletCtx?.stats) {
      applySaved(outletCtx.stats);
      return;
    }

    if (!outletCtx?.statsLoading) {
      getUserStats().then(applySaved).catch(() => {});
    }
  }, [outletCtx?.stats, outletCtx?.statsLoading]);

  const handleAnalysisComplete = (result: ResumeAnalysis, filename: string) => {
    userUploadedRef.current = true;
    setIsHydratedSaved(false);
    setAnalysis(result);
    setAnalyzedFilename(filename);
    if (scrollTimerRef.current !== null) {
      window.clearTimeout(scrollTimerRef.current);
    }
    scrollTimerRef.current = window.setTimeout(() => {
      document.getElementById("analysis-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
      scrollTimerRef.current = null;
    }, 300);
  };

  return (
    <div className="max-w-6xl mx-auto space-y-8 animate-fade-in">
      {/* Header */}
      <div>
        <div className="flex items-center gap-2 mb-2 text-blue-400 text-xs font-semibold uppercase tracking-wider">
          <FileText size={15} />
          <span>Resume Intelligence</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
          ATS Resume Analyzer
        </h1>
        <p className="mt-1 text-slate-400 text-xs sm:text-sm max-w-xl leading-relaxed">
          Upload your PDF resume to measure role fit, catch prioritized skill gaps accurately, and get a grounded recruiter pitch.
        </p>
      </div>

      {/* Upload Card */}
      <div className="max-w-3xl">
        <UploadResumeCard onAnalysisComplete={handleAnalysisComplete} />
      </div>

      {/* Saved Report Loading Skeleton */}
      {!analysis && outletCtx?.statsLoading && (
        <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] animate-pulse space-y-4">
          <div className="h-4 w-48 bg-slate-800 rounded" />
          <div className="h-24 w-full bg-slate-800/60 rounded-xl" />
        </div>
      )}

      {/* Analysis Panel */}
      {analysis && (
        <div id="analysis-panel" className="scroll-mt-20 space-y-6 pt-2">
          <div className="flex items-center gap-4 my-4">
            <div className="flex-1 h-px bg-white/[0.08]" />
            <span className="text-xs font-semibold text-blue-400 flex items-center gap-2 uppercase tracking-wider">
              <Zap size={13} /> {isHydratedSaved ? "Latest Saved Resume Report" : "Detailed Analysis Report"}
            </span>
            <div className="flex-1 h-px bg-white/[0.08]" />
          </div>

          <ResumeAnalysisPanel analysis={analysis} filename={analyzedFilename} />

          {/* Action Next-Steps Bar */}
          <div className="p-5 rounded-2xl bg-slate-900/70 border border-white/[0.08] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h3 className="font-display font-semibold text-sm text-slate-100 mb-0.5">
                Turn These Insights Into Action
              </h3>
              <p className="text-xs text-slate-400">
                Test your resume claims in a realistic AI interview or build a study roadmap for your remaining gaps.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 shrink-0">
              <button
                type="button"
                onClick={() => navigate("/dashboard/roadmap")}
                className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-white/10 font-semibold text-xs transition-colors"
              >
                <Map size={13} /> Build 8-Week Roadmap
              </button>
              <button
                type="button"
                onClick={() => navigate("/dashboard/interview")}
                className="flex items-center gap-2 px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs transition-colors shadow-lg shadow-blue-600/25"
              >
                <Play size={13} fill="currentColor" /> Practice Mock Interview
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
