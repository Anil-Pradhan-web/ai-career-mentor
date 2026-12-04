import React, { useEffect, useState } from "react";
import { Map, Loader2, Sparkles, History, AlertCircle } from "lucide-react";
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
  "Software Engineer": ["Data Structures & Algorithms", "System Design", "RESTful APIs", "CI/CD Pipelines"],
  "Frontend Developer": ["React Framework", "State Management Redux", "Web Performance Optimization", "Bundle Optimization"],
  "Backend Developer": ["RESTful APIs", "Database Performance Tuning", "Microservices Patterns", "Docker Containers"],
  "Full Stack Developer": ["React Framework", "RESTful APIs", "Database Performance Tuning", "Docker Containers"],
  "Mobile App Developer (Android)": ["Kotlin Android", "Jetpack Compose", "Mobile App Automation", "RESTful APIs"],
  "Mobile App Developer (iOS)": ["Swift iOS", "SwiftUI Framework", "Mobile App Automation", "RESTful APIs"],
  "Data Scientist": ["Data Analysis Pandas", "Statistics A-B Testing", "Supervised Learning XGBoost", "Scikit-Learn ML"],
  "Data Analyst": ["SQL Advanced Queries", "Data Analysis Pandas", "Statistics A-B Testing", "Product Analytics KPIs"],
  "Machine Learning Engineer": ["PyTorch Neural Networks", "Supervised Learning XGBoost", "Scikit-Learn ML", "MLflow Pipelines"],
  "Deep Learning Engineer": ["PyTorch Neural Networks", "TensorFlow Deep Learning", "Attention Mechanisms", "LLM Inference Speedups"],
  "Generative AI / LLM Engineer": ["NLP Transformers", "RAG Systems Development", "Vector Databases Integration", "LLM Fine-tuning LoRA"],
  "Computer Vision Engineer": ["OpenCV Image Processing", "CNNs Computer Vision", "YOLO Object Detection", "PyTorch Neural Networks"],
  "NLP Engineer": ["NLP Transformers", "Tokenization NLP", "Attention Mechanisms", "Prompt Engineering"],
  "MLOps Engineer": ["Model Registry MLOps", "MLflow Pipelines", "DVC Data Version", "Kubernetes Orchestration"],
  "Data Engineer": ["ETL Pipelines Airflow", "Apache Spark Big Data", "Data Quality and DBT", "Data Warehousing Scale"],
  "DevOps Engineer": ["CI-CD Pipelines", "Docker Containers", "Kubernetes Orchestration", "Terraform IaC"],
  "Site Reliability Engineer (SRE)": ["High Availability Design", "Prometheus Grafana", "Chaos Engineering Practices", "Log Aggregation Systems"],
  "Cloud Engineer": ["AWS Core Services", "AWS Lambda Serverless", "Terraform IaC", "Cloud Migrations"],
  "Cloud Architect": ["System Design High Level", "AWS Core Services", "High Availability Design", "Microservices Patterns"],
  "Cybersecurity Analyst": ["SIEM Security Monitoring", "OWASP Top 10", "Network Security Firewall", "Threat Modeling"],
  "Security Engineer": ["OWASP Top 10", "DevSecOps Pipeline Security", "Identity Access Management", "Cryptography AES RSA"],
  "Penetration Tester": ["Kali Linux Pentesting", "Nmap Network Scan", "Burp Suite Testing", "OWASP Top 10"],
  "Product Manager": ["Product Lifecycle Agile", "Writing PRDs", "Product AB Testing", "Product Analytics KPIs"],
  "Technical Product Manager": ["Writing PRDs", "System Design High Level", "System Metrics Analytics", "Product Lifecycle Agile"],
  "UI/UX Designer": ["Wireframing UX", "User Flows UX", "Figma Design Systems", "User Research Methodology"],
  "Blockchain Developer": ["Ethereum Blockchain", "Solidity Smart Contracts", "Web3 Blockchain", "Layer 2 Rollups"],
  "Game Developer": ["Unity Architecture", "C# Scripting Unity", "Unreal Engine", "Data Structures Algorithms"],
  "AR/VR Developer": ["WebXR Spatial Development", "ARCore ARKit Mobile", "Spatial Audio Design", "Unity Architecture"],
  "Embedded Systems / IoT Engineer": ["Embedded C Programming", "RTOS Task Scheduling", "Linux System Internals", "Network Security Firewall"],
  "Robotics & Automation Engineer": ["ROS Robot OS", "Kinematics Robotics", "Embedded C Programming", "OpenCV Image Processing"],
  "QA / Test Engineer": ["Selenium Automation", "API Automation Testing", "Jest Testing", "Load and Performance Testing"],
  "Solutions Architect": ["System Design High Level", "Microservices Patterns", "AWS Core Services", "High Availability Design"],
  "Research Engineer": ["Applied AI Research", "PyTorch Neural Networks", "Attention Mechanisms", "LLM Inference Speedups"],
};

function parseSkillGapInput(raw: string): string[] {
  const items: string[] = [];
  let current = "";
  let depth = 0;

  for (const ch of raw) {
    if (ch === "(" || ch === "[" || ch === "{") {
      depth += 1;
      current += ch;
    } else if (ch === ")" || ch === "]" || ch === "}") {
      depth = Math.max(0, depth - 1);
      current += ch;
    } else if (ch === "," && depth === 0) {
      const cleaned = current.trim();
      if (cleaned) items.push(cleaned);
      current = "";
    } else {
      current += ch;
    }
  }

  const tail = current.trim();
  if (tail) items.push(tail);
  return items;
}

export default function RoadmapPage() {
  const [config, setConfig] = useState<any>(null);
  const [selectedRole, setSelectedRole] = useState("Software Engineer");
  const [resumeRole, setResumeRole] = useState<string | null>(null);
  const [customGaps, setCustomGaps] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "done" | "error">("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [roadmap, setRoadmap] = useState<RoadmapResponse | null>(null);
  const [historyList, setHistoryList] = useState<any[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [expLevel, setExpLevel] = useState<"beginner_to_intermediate" | "intermediate_to_advanced">("intermediate_to_advanced");

  useEffect(() => {
    let cancelled = false;

    Promise.allSettled([getMarketConfig(), getUserStats()]).then(([cfgRes, statsRes]) => {
      if (cancelled) return;
      const ra = statsRes.status === "fulfilled" ? statsRes.value?.lastResumeAnalysis : null;
      const foundResumeRole = ra?.target_role || ra?.analysis?.target_role;
      const resumeGaps = ra?.skill_gaps || ra?.analysis?.skill_gaps || [];

      if (cfgRes.status === "fulfilled") {
        setConfig(cfgRes.value);
        if (!foundResumeRole && cfgRes.value.roles?.length) {
          setSelectedRole(cfgRes.value.roles[0]);
        }
      }
      if (foundResumeRole) {
        setResumeRole(foundResumeRole);
        setSelectedRole(foundResumeRole);
      }
      if (Array.isArray(resumeGaps) && resumeGaps.length > 0) {
        setCustomGaps(resumeGaps.join(", "));
      }
    });

    getRoadmapHistory()
      .then((data) => {
        if (cancelled) return;
        if (data?.history?.length > 0) {
          setHistoryList(data.history);
          const latest = data.history[0];
          setRoadmap({ id: latest.id, target_role: latest.target_role, weeks: latest.weeks });
          setStatus("done");
        }
      })
      .catch((err) => {
        if (cancelled) return;
        console.error("Failed to fetch roadmap history:", err);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const handleGenerate = async () => {
    setStatus("loading");
    setErrorMessage(null);
    let gaps = parseSkillGapInput(customGaps);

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
      window.dispatchEvent(new Event("rateLimitUpdated"));
      toast.success("8-Week Syllabus Generated!");
      getRoadmapHistory()
        .then((data) => setHistoryList(data?.history || []))
        .catch(() => {});
    } catch (err: any) {
      setStatus("error");
      const detail = err?.response?.data?.detail;
      const msg = (typeof detail === "string" && detail) || err?.message || "Failed to generate roadmap";
      setErrorMessage(msg);
      if (err?.response?.status !== 429) {
        toast.error(msg);
      }
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteRoadmap(id);
      setHistoryList((prev) => prev.filter((h) => h.id !== id));
      if (roadmap?.id === id) {
        setRoadmap(null);
        setStatus("idle");
      }
      toast.success("Roadmap removed");
    } catch {
      toast.error("Delete failed");
    }
  };

  const handleWeekToggled = (roadmapId: string | undefined, weekNum: number, completed: boolean) => {
    if (!roadmapId) return;
    setRoadmap((prev) => {
      if (!prev || prev.id !== roadmapId) return prev;
      return {
        ...prev,
        weeks: prev.weeks.map((w) => (w.week === weekNum ? { ...w, completed } : w)),
      };
    });
    setHistoryList((prev) =>
      prev.map((item) =>
        item.id === roadmapId && Array.isArray(item.weeks)
          ? {
              ...item,
              weeks: item.weeks.map((w: any) => (w.week === weekNum ? { ...w, completed } : w)),
            }
          : item
      )
    );
  };

  const availableRoles: string[] = config?.roles || Object.keys(ROLE_DEFAULT_SKILLS);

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
            type="button"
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
            <label htmlFor="roadmap-role-select" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Target Engineering Role
            </label>
            <select
              id="roadmap-role-select"
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value)}
              className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 focus:outline-none focus:border-purple-500"
            >
              {selectedRole && !availableRoles.includes(selectedRole) && (
                <option value={selectedRole}>
                  {selectedRole}{resumeRole === selectedRole ? " (From Resume)" : ""}
                </option>
              )}
              {availableRoles.map((role: string) => (
                <option key={role} value={role}>
                  {role}
                </option>
              ))}
            </select>
          </div>

          {/* Level */}
          <div>
            <span id="roadmap-level-label" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
              Target Level
            </span>
            <div role="group" aria-labelledby="roadmap-level-label" className="grid grid-cols-2 gap-2">
              <button
                type="button"
                aria-pressed={expLevel === "beginner_to_intermediate"}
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
                aria-pressed={expLevel === "intermediate_to_advanced"}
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
          <label htmlFor="roadmap-skill-gaps" className="block text-xs font-semibold text-slate-300 mb-2 uppercase tracking-wider">
            Focus Skill Gaps (Comma-separated)
          </label>
          <input
            id="roadmap-skill-gaps"
            type="text"
            value={customGaps}
            onChange={(e) => setCustomGaps(e.target.value)}
            placeholder="e.g. System Design, Kafka, Distributed Caching, Kubernetes"
            className="w-full bg-slate-900 border border-white/[0.08] rounded-xl px-4 py-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-purple-500"
          />
        </div>

        <button
          type="button"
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
        {status === "error" && errorMessage && (
          <div role="alert" className="flex items-center gap-2.5 p-3 rounded-xl bg-rose-500/10 border border-rose-500/25 text-rose-300 text-xs">
            <AlertCircle size={15} className="shrink-0 text-rose-400" />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>

      {/* Roadmap Panel View */}
      {roadmap && (
        <div className="pt-2">
          <RoadmapPanel roadmap={roadmap} onWeekToggled={handleWeekToggled} />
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
