import React, { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { History, FileText, X } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { toast } from "react-hot-toast";
import { getInterviewHistory, deleteInterview, getInterviewDetails, getUserStats } from "@/services/api";
import InterviewWizard from "@/components/interview/InterviewWizard";
import InterviewInterface from "@/components/interview/InterviewInterface";
import InterviewHistory from "@/components/interview/InterviewHistory";
import InterviewScorecard from "@/components/interview/InterviewScorecard";

const ACTIVE_SESSION_STORAGE_KEY = "active_interview_session";

interface ActiveInterviewConfig {
  sessionId: string;
  role: string;
  company: any;
}

function readPersistedSession(): ActiveInterviewConfig | null {
  try {
    const raw = sessionStorage.getItem(ACTIVE_SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (parsed && typeof parsed.sessionId === "string" && parsed.role) {
      return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return null;
}

function writePersistedSession(cfg: ActiveInterviewConfig | null) {
  try {
    if (!cfg) {
      sessionStorage.removeItem(ACTIVE_SESSION_STORAGE_KEY);
    } else {
      sessionStorage.setItem(ACTIVE_SESSION_STORAGE_KEY, JSON.stringify(cfg));
    }
  } catch {
    // ignore storage errors
  }
}

export default function InterviewPage() {
  const [restoredSession] = useState<ActiveInterviewConfig | null>(() => readPersistedSession());
  const [view, setView] = useState<"wizard" | "active" | "result">(() => (restoredSession ? "active" : "wizard"));
  const [sessionData, setSessionData] = useState<ActiveInterviewConfig | null>(() => restoredSession);
  const [pendingSession, setPendingSession] = useState<ActiveInterviewConfig | null>(null);

  const [finalScore, setFinalScore] = useState<number | null>(null);
  const [finalFeedback, setFinalFeedback] = useState<string>("");
  const [scorecardData, setScorecardData] = useState<any | null>(null);

  const [history, setHistory] = useState<any[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [selectedSession, setSelectedSession] = useState<any | null>(null);

  const [showResumeModal, setShowResumeModal] = useState(false);
  const [checkingResume, setCheckingResume] = useState(false);

  useEffect(() => {
    getInterviewHistory().then((data) => setHistory(data.history || [])).catch(console.error);
  }, []);

  useEffect(() => {
    if (!showResumeModal) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowResumeModal(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [showResumeModal]);

  const activateSession = (cfg: ActiveInterviewConfig) => {
    writePersistedSession(cfg);
    setSelectedSession(null);
    setSessionData(cfg);
    setPendingSession(null);
    setView("active");
  };

  const handleStart = async (role: string, company: any) => {
    setSelectedSession(null);
    const nextConfig: ActiveInterviewConfig = {
      sessionId: crypto.randomUUID(),
      role,
      company,
    };

    setCheckingResume(true);
    try {
      const stats = await getUserStats();
      if (!stats.lastResumeAnalysis) {
        setPendingSession(nextConfig);
        setShowResumeModal(true);
        return;
      }
    } catch (err) {
      console.error("Resume check failed", err);
    } finally {
      setCheckingResume(false);
    }

    activateSession(nextConfig);
  };

  const handleEnd = (score: number, feedback: string, scorecard?: any) => {
    writePersistedSession(null);
    setFinalScore(score);
    setFinalFeedback(feedback);
    setScorecardData(scorecard || null);
    setView("result");
    window.dispatchEvent(new Event("rateLimitUpdated"));
    getInterviewHistory().then((data) => setHistory(data.history || [])).catch(console.error);
  };

  const handleDeleteHistory = async (id: string) => {
    try {
      await deleteInterview(id);
      setHistory((prev) => prev.filter((h) => h.id !== id));
      if (selectedSession && selectedSession.id === id) {
        setSelectedSession(null);
      }
      toast.success("Session deleted");
    } catch (err) {
      console.error(err);
      toast.error("Failed to delete interview session");
    }
  };

  const handleSelectHistory = async (session: any) => {
    try {
      const details = await getInterviewDetails(session.id);
      setSelectedSession(details);
      setShowHistory(false);
    } catch (err) {
      console.error(err);
      toast.error("Failed to load session details");
    }
  };

  const formatDetailDate = (val?: string) => {
    if (!val) return "Recently";
    const parsed = new Date(val);
    return Number.isNaN(parsed.getTime()) ? "Recently" : parsed.toLocaleDateString();
  };

  return (
    <div className={`${view === "active" ? "w-full space-y-4" : "max-w-6xl mx-auto space-y-6"} animate-fade-in`}>
      {/* Top action bar when in wizard mode */}
      {view === "wizard" && (
        <div className="flex flex-wrap items-center justify-between gap-3 pb-2">
          <div>
            <span className="text-xs font-semibold text-cyan-400 uppercase tracking-wider">AI Simulation Arena</span>
            <h1 className="text-2xl sm:text-3xl font-display font-bold text-slate-100 tracking-tight mt-1">
              Adaptive Mock Interview
            </h1>
          </div>

          {history.length > 0 && (
            <button
              type="button"
              onClick={() => setShowHistory(true)}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-900 border border-white/[0.08] hover:border-white/[0.15] text-slate-300 text-xs font-medium transition-colors"
            >
              <History size={14} /> Past Sessions ({history.length})
            </button>
          )}
        </div>
      )}

      {/* Main Flow */}
      {view === "wizard" && (
        <InterviewWizard onStart={handleStart} loading={checkingResume} />
      )}

      {view === "active" && sessionData && (
        <InterviewInterface
          initialSessionId={sessionData.sessionId}
          role={sessionData.role}
          company={sessionData.company}
          onEnd={handleEnd}
          onBack={() => {
            writePersistedSession(null);
            setSessionData(null);
            setView("wizard");
            getInterviewHistory().then((data) => setHistory(data.history || [])).catch(() => {});
          }}
        />
      )}

      {view === "result" && (
        <InterviewScorecard
          score={finalScore}
          rawFeedback={finalFeedback}
          scorecardData={scorecardData}
          role={sessionData?.role || "Engineering Candidate"}
          companyName={sessionData?.company?.name || "Target Tech Company"}
          onRetake={() => {
            writePersistedSession(null);
            setSessionData(null);
            setFinalScore(null);
            setFinalFeedback("");
            setScorecardData(null);
            setView("wizard");
          }}
          onViewHistory={() => setShowHistory(true)}
        />
      )}

      {/* History Modal */}
      {showHistory && (
        <InterviewHistory
          history={history}
          onSelect={handleSelectHistory}
          onDelete={handleDeleteHistory}
          onClose={() => setShowHistory(false)}
        />
      )}

      {/* Selected Session Details View */}
      {selectedSession && (
        <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] space-y-4">
          <div className="flex items-center justify-between border-b border-white/[0.06] pb-4">
            <div>
              <div className="text-xs text-slate-400">Past Session Details</div>
              <h2 className="text-lg font-bold text-slate-100">
                {selectedSession.target_role || selectedSession.role || "Mock Interview"}
                {selectedSession.company_name ? ` @ ${selectedSession.company_name}` : ""}
              </h2>
            </div>
            <button
              type="button"
              aria-label="Close session details"
              onClick={() => setSelectedSession(null)}
              className="p-1.5 rounded-lg text-slate-400 hover:text-white"
            >
              <X size={18} />
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
            <span>
              Score:{" "}
              <strong className="text-emerald-400">
                {selectedSession.score !== null && selectedSession.score !== undefined ? `${selectedSession.score}/100` : "In Progress"}
              </strong>
            </span>
            {selectedSession.status && (
              <span className="capitalize text-slate-400">Status: {selectedSession.status.replace("_", " ")}</span>
            )}
            <span>Date: {formatDetailDate(selectedSession.created_at)}</span>
          </div>

          <div className="space-y-3 max-h-96 overflow-y-auto p-4 rounded-xl bg-slate-900/60 border border-white/[0.04]">
            {selectedSession.chat_history
              ?.filter((msg: any) => msg?.type !== "session_meta" && msg?.role !== "system" && msg?.content)
              .map((msg: any, idx: number) => (
                <div
                  key={idx}
                  className={`p-3 rounded-lg text-xs leading-relaxed ${
                    msg.role === "candidate"
                      ? "bg-blue-600/10 border border-blue-500/20 text-blue-200 ml-6"
                      : "bg-slate-800/80 border border-white/[0.06] text-slate-200 mr-6"
                  }`}
                >
                  <div className="text-[10px] uppercase font-semibold text-slate-400 mb-1">
                    {msg.role === "candidate"
                      ? "You"
                      : msg.type === "feedback"
                        ? "Evaluation Scorecard"
                        : "AI Interviewer"}
                  </div>
                  {msg.type === "feedback" ? (
                    <div className="markdown-content prose prose-invert max-w-none text-xs">
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    </div>
                  ) : (
                    <div className="markdown-content text-xs">
                      <ReactMarkdown>{msg.content}</ReactMarkdown>
                    </div>
                  )}
                  {msg.problem_card && (msg.problem_card.title || msg.problem_card.statement) && (
                    <div className="mt-2 p-2.5 rounded-lg bg-[#090D16] border border-cyan-500/25 space-y-1">
                      {msg.problem_card.title && (
                        <div className="text-[11px] font-semibold text-cyan-300">{msg.problem_card.title}</div>
                      )}
                      {msg.problem_card.statement && (
                        <div className="text-[11px] text-slate-300 whitespace-pre-wrap">{msg.problem_card.statement}</div>
                      )}
                    </div>
                  )}
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Resume Check Required Modal */}
      {showResumeModal && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="resume-required-title"
          onClick={(e) => {
            if (e.target === e.currentTarget) setShowResumeModal(false);
          }}
          className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4"
        >
          <div className="max-w-md w-full p-6 rounded-2xl bg-[#0F172A] border border-white/[0.08] space-y-4 shadow-2xl">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
              <FileText size={20} />
            </div>
            <h3 id="resume-required-title" className="text-base font-bold text-slate-100">
              Resume Analysis Recommended
            </h3>
            <p className="text-xs text-slate-400 leading-relaxed">
              Technical interviews ask realistic questions based on your background and projects. Upload your resume first in the Resume ATS Scanner for an optimal adaptive experience.
            </p>
            <div className="flex items-center justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => {
                  setShowResumeModal(false);
                  if (pendingSession) {
                    activateSession(pendingSession);
                  }
                }}
                className="px-4 py-2 rounded-xl text-xs font-medium text-slate-400 hover:text-white"
              >
                Continue Anyway
              </button>
              <Link
                to="/dashboard/resume"
                onClick={() => {
                  setPendingSession(null);
                  setShowResumeModal(false);
                }}
                className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold no-underline"
              >
                Upload Resume First
              </Link>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
