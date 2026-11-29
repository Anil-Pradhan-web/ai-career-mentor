import React from "react";
import { FileText, Mic, Map, TrendingUp, Share2 } from "lucide-react";

const CORE_TOOLS = [
  {
    title: "Resume & ATS Diagnostic",
    desc: "Scores keyword alignment against target role benchmarks, highlights missing skills accurately, and rewrites weak bullets into grounded Google XYZ phrasing.",
    icon: FileText,
    tag: "PDF Audit",
    span: "md:col-span-3",
  },
  {
    title: "Technical & Behavioral Mock",
    desc: "Practice 6-round realistic loops or 5-step topic drills with an adaptive AI interviewer, Edge-TTS voice playback, Monaco code IDE, and a 360° scorecard.",
    icon: Mic,
    tag: "Voice + Code IDE",
    span: "md:col-span-3",
  },
  {
    title: "8-Week Career Roadmap",
    desc: "Converts your skill gaps into a week-by-week plan with capstone project milestones, progress tracking, and curated study links.",
    icon: Map,
    tag: "Skill Plan",
    span: "md:col-span-2",
  },
  {
    title: "Live Market Intelligence",
    desc: "Queries live Tavily and Serper search results to surface regional salary bands, active hiring companies, skill frequency, and negotiation playbooks.",
    icon: TrendingUp,
    tag: "Tavily + Serper",
    span: "md:col-span-2",
  },
  {
    title: "LinkedIn Profile Optimizer",
    desc: "Generates keyword-indexed headlines, structured About bios, ATS skills, tailored outreach DMs, and project post drafts from your profile.",
    icon: Share2,
    tag: "Outreach & Brand",
    span: "md:col-span-2",
  },
];

export default function Features() {
  return (
    <section id="features" className="py-20 sm:py-28 px-4 sm:px-6 bg-[#080C14]">
      <div className="max-w-6xl mx-auto">
        {/* Section Header */}
        <div className="text-center mb-14 max-w-2xl mx-auto">
          <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-100 tracking-tight mb-4">
            Five AI Workspaces Built for Your Next Offer
          </h2>
          <p className="text-sm sm:text-base text-slate-400 leading-relaxed font-normal">
            Five specialized tools working off one verified resume baseline—from ATS diagnostics and live market intelligence to daily interview practice.
          </p>
        </div>

        {/* 2 + 3 Balanced Bento Grid */}
        <div className="grid grid-cols-1 md:grid-cols-6 gap-6">
          {CORE_TOOLS.map((tool) => {
            const Icon = tool.icon;
            return (
              <div
                key={tool.title}
                className={`${tool.span} p-7 rounded-2xl bg-[#0B0F19] border border-white/[0.08] hover:border-slate-700 transition-colors duration-200 flex flex-col justify-between`}
              >
                <div>
                  <div className="flex items-center justify-between mb-5">
                    <div className="w-10 h-10 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400">
                      <Icon size={18} />
                    </div>
                    <span className="text-[11px] font-semibold text-slate-400 px-2.5 py-1 rounded-md bg-slate-900 border border-slate-800">
                      {tool.tag}
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-slate-100 mb-2">
                    {tool.title}
                  </h3>

                  <p className="text-sm text-slate-400 leading-relaxed font-normal">
                    {tool.desc}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
