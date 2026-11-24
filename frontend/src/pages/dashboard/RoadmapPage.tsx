import React, { useEffect, useState } from "react";
import { Map, Loader2, Sparkles, History, BookmarkCheck, CheckCircle2 } from "lucide-react";
import { toast } from "react-hot-toast";
import {
  generateRoadmap,
  getRoadmapHistory,
  deleteRoadmap,
  getMarketConfig,
  getUserStats,
} from "@/services/api";
import { RoadmapResponse } from "@/types";
import RoadmapPanel from "@/components/RoadmapPanel";
import RoadmapHistory from "@/components/RoadmapHistory";

const ROLE_DEFAULT_SKILLS: Record<string, string[]> = {
  "Machine Learning Engineer": ["Linear Algebra & Calculus", "Feature Engineering", "Deep Learning with PyTorch", "MLOps & Serving"],
  "Data Scientist": ["Exploratory Data Analysis", "Predictive Modeling", "Statistical Testing", "SQL Optimization"],
  "Software Engineer": ["Data Structures & Algorithms", "System Design", "APIs & Databases", "Testing & CI/CD"],
  "Frontend Developer": ["React & TypeScript", "State Management", "Tailwind CSS & Responsive UI", "Web Performance"],
  "Backend Developer": ["FastAPI & Microservices", "PostgreSQL & Indexing", "Redis Caching", "Docker & Kubernetes"],
  "Full Stack Developer": ["React & Node/FastAPI", "Database Modeling", "Auth & Security", "Cloud Deployments"],
  "DevOps Engineer": ["CI/CD Automation", "Docker & Kubernetes", "Terraform & IaC", "Monitoring & Telemetry"],
};

export default function RoadmapPage() {
  const [config, setConfig] = useState<any>(null);
  const [selectedRole, setSelectedRole] = useState("Software Engineer");
  const [customGaps, setCustomGaps] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [roadmap, setRoadmap] = useState<RoadmapResponse | null>(null);
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [expLevel, setExpLevel] = useState<"beginner_to_intermediate" | "intermediate_to_advanced">("intermediate_to_advanced");

  useEffect(() => {
    getMarketConfig()
      .then((data) => {
        setConfig(data);
        if (data.roles?.length) setSelectedRole(data.roles[0]);
      })
      .catch(console.error);

    getUserStats()
      .then((stats) => {
        if (stats?.lastResumeAnalysis) {
          const ra = stats.lastResumeAnalysis;
          const target = ra.target_role;
          const gaps = ra.skill_gaps || [];
          if (target) setSelectedRole(target);
          if (gaps.length > 0) setCustomGaps(gaps.join(", "));
        }
      })
      .catch(console.error);

    getRoadmapHistory()
      .then((data) => {
        if (data.history?.length > 0) {
          setHistoryList(data.history);
          const latest = data.history[0];
          setRoadmap({ id: latest.id, target_role: latest.target_role, weeks: latest.weeks });
          setStatus("done");
        }
      })
      .catch(console.error);
  }, []);

  const handleGenerate = async () => {
    setStatus("loading");
    let gaps = customGaps
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);

    if (gaps.length === 0) {
      gaps = ROLE_DEFAULT_SKILLS[selectedRole] || [
        `${selectedRole} Core Foundations`,
        `${selectedRole} Advanced Architectures`,
        `${selectedRole} Hands-on Implementation`,
      ];
    }

    try {
      const result = await generateRoadmap(selectedRole, gaps, undefined, expLevel);
      setRoadmap(result);
      setStatus("done");
      toast.success("8-Week Syllabus Generated!");
      getRoadmapHistory().then((data) => setHistoryList(data.history || []));
    } catch (err: any) {
      setStatus("error");
      toast.error(err.message || "Failed to generate roadmap");
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteRoadmap(id);
      setHistoryList((prev) => prev.filter((h) => h.id !== id));
      toast.success("Roadmap removed");
    } catch {
      toast.error("Delete failed");
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-2 text-purple-400 text-xs font-semibold uppercase tracking-wider">
            <Map size={15} />
            <span>Curriculum Generator</span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight">
            Dynamic 8-Week Roadmap
          </h1>
          <p className="mt-1 text-slate-400 text-xs sm:text-sm max-w-xl leading-relaxed">
            Generate an industry-vetted week-by-week curriculum mapped specifically to your skill gaps and target title.
          </p>
        </div>

        {historyList.length > 0 && (
          <button
            onClick={() => setShowHistory(true)}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 border border-white/[0.08] hover:border-white/[0.15] text-slate-300 text-xs font-medium transition-colors self-start"
          >
            <History size={14} /> View Saved ({historyList.length})
          </button>
        )}
      </div>

      {/* Generator Form */}
      <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] space-y-5">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Target Role Selector */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Target Engineering Role
            </label>
            <select
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value)}
              className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-purple-500"
            >
              {(config?.roles || Object.keys(ROLE_DEFAULT_SKILLS)).map((role: string) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </div>

          {/* Level */}
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Target Level
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setExpLevel("beginner_to_intermediate")}
                className={`py-2 px-3 rounded-xl text-xs font-medium border transition-colors ${
                  expLevel === "beginner_to_intermediate"
                    ? "bg-purple-600/20 border-purple-500 text-purple-300"
                    : "bg-slate-900 border-white/[0.08] text-slate-400"
                }`}
              >
                Mid-Level (L4)
              </button>
              <button
                type="button"
                onClick={() => setExpLevel("intermediate_to_advanced")}
                className={`py-2 px-3 rounded-xl text-xs font-medium border transition-colors ${
                  expLevel === "intermediate_to_advanced"
                    ? "bg-purple-600/20 border-purple-500 text-purple-300"
                    : "bg-slate-900 border-white/[0.08] text-slate-400"
                }`}
              >
                Senior / Lead (L5+)
              </button>
            </div>
          </div>
        </div>

        {/* Skill gaps */}
        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
            Focus Skill Gaps (Comma-separated)
          </label>
          <input
            type="text"
            value={customGaps}
            onChange={(e) => setCustomGaps(e.target.value)}
            placeholder="e.g. System Design, Kafka, Distributed Caching, Kubernetes"
            className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-purple-500"
          />
        </div>

        <button
          onClick={handleGenerate}
          disabled={status === "loading"}
          className="w-full sm:w-auto px-6 py-3 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white font-semibold text-xs transition-all shadow-lg shadow-purple-600/25 flex items-center justify-center gap-2 disabled:opacity-50"
        >
          {status === "loading" ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>Architecting 8-Week Curriculum...</span>
            </>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>Generate 8-Week Roadmap</span>
            </>
          )}
        </button>
      </div>

      {/* Roadmap Panel View */}
      {roadmap && (
        <div className="pt-2">
          <RoadmapPanel roadmap={roadmap} />
        </div>
      )}

      {/* History Modal */}
      {showHistory && (
        <RoadmapHistory
          history={historyList}
          onSelect={(item) => {
            setRoadmap({ id: item.id, target_role: item.target_role, weeks: item.weeks });
            setShowHistory(false);
          }}
          onDelete={handleDelete}
          onClose={() => setShowHistory(false)}
        />
      )}
    </div>
  );
}
