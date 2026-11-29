import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileText, Zap, Play, Map } from "lucide-react";
import UploadResumeCard from "@/components/UploadResumeCard";
import ResumeAnalysisPanel from "@/components/ResumeAnalysisPanel";
import { ResumeAnalysis } from "@/types";

export default function ResumePage() {
  const navigate = useNavigate();
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null);
  const [analyzedFilename, setAnalyzedFilename] = useState<string>("");

  const handleAnalysisComplete = (result: ResumeAnalysis, filename: string) => {
    setAnalysis(result);
    setAnalyzedFilename(filename);
    setTimeout(() => {
      document.getElementById("analysis-panel")?.scrollIntoView({ behavior: "smooth", block: "start" });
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
          Upload your PDF resume to measure role fit, catch skill gaps accurately, and upgrade bullets without fabricated metrics.
        </p>
      </div>

      {/* Upload Card */}
      <div className="max-w-3xl">
        <UploadResumeCard onAnalysisComplete={handleAnalysisComplete} />
      </div>

      {/* Analysis Panel */}
      {analysis && (
        <div id="analysis-panel" className="space-y-6 pt-2">
          <div className="flex items-center gap-4 my-4">
            <div className="flex-1 h-px bg-white/[0.08]" />
            <span className="text-xs font-semibold text-blue-400 flex items-center gap-2 uppercase tracking-wider">
              <Zap size={13} /> Detailed Analysis Report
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
                onClick={() => navigate("/dashboard/roadmap")}
                className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-white/10 font-semibold text-xs transition-colors"
              >
                <Map size={13} /> Build 8-Week Roadmap
              </button>
              <button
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
