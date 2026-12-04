import React, { useState } from "react";
import {
    CheckCircle2,
    AlertCircle,
    RotateCcw,
    ChevronDown,
    ChevronUp,
    ShieldCheck,
    History,
    Lightbulb,
} from "lucide-react";
import ReactMarkdown from "react-markdown";

interface QuestionReviewItem {
    question_number: number;
    question: string;
    score: number;
    candidate_takeaway?: string;
    gold_standard_answer?: string;
}

interface ScorecardData {
    overall_score: number;
    hiring_verdict?: string;
    executive_summary?: string;
    category_scores?: {
        technical_depth?: number | null;
        problem_solving?: number | null;
        communication?: number | null;
        culture_fit?: number | null;
    };
    strengths?: string[];
    improvements?: string[];
    advice?: string[];
    question_reviews?: QuestionReviewItem[];
}

interface Props {
    score: number | null;
    rawFeedback: string;
    scorecardData?: ScorecardData | null;
    role: string;
    companyName: string;
    onRetake: () => void;
    onViewHistory: () => void;
}

export default function InterviewScorecard({
    score,
    rawFeedback,
    scorecardData,
    role,
    companyName,
    onRetake,
    onViewHistory,
}: Props) {
    const [openQuestions, setOpenQuestions] = useState<Record<number, boolean>>({});

    const toggleQuestion = (num: number) => {
        setOpenQuestions((prev) => ({ ...prev, [num]: !prev[num] }));
    };

    const finalScore =
        score !== null && score !== undefined
            ? Math.round(score)
            : scorecardData?.overall_score !== null && scorecardData?.overall_score !== undefined
                ? Math.round(scorecardData.overall_score)
                : 0;

    let verdict = scorecardData?.hiring_verdict;
    if (!verdict) {
        if (finalScore >= 88) verdict = "Strong Hire";
        else if (finalScore >= 75) verdict = "Hire";
        else if (finalScore >= 65) verdict = "Leaning Hire";
        else if (finalScore >= 50) verdict = "Leaning No Hire";
        else verdict = "No Hire";
    }

    const getVerdictClasses = (v: string) => {
        if (v === "Strong Hire") return "bg-emerald-500/15 border-emerald-500/30 text-emerald-300";
        if (v === "Hire") return "bg-cyan-500/15 border-cyan-500/30 text-cyan-300";
        if (v === "Leaning Hire") return "bg-amber-500/15 border-amber-500/30 text-amber-300";
        if (v === "Leaning No Hire") return "bg-orange-500/15 border-orange-500/30 text-orange-300";
        return "bg-rose-500/15 border-rose-500/30 text-rose-300";
    };

    const toCategoryScore = (val?: number | null): number | null =>
        typeof val === "number" && Number.isFinite(val) ? Math.round(val) : null;

    const categories = [
        { label: "Technical", score: toCategoryScore(scorecardData?.category_scores?.technical_depth), bar: "bg-blue-500" },
        { label: "Problem Solving", score: toCategoryScore(scorecardData?.category_scores?.problem_solving), bar: "bg-indigo-500" },
        { label: "Communication", score: toCategoryScore(scorecardData?.category_scores?.communication), bar: "bg-cyan-500" },
        { label: "Company Fit", score: toCategoryScore(scorecardData?.category_scores?.culture_fit), bar: "bg-emerald-500" },
    ];

    const isLowOrIncomplete = verdict === "Incomplete" || finalScore < 50;
    const hasExplicitStrengths = Boolean(scorecardData?.strengths?.length);

    const strengths = (
        hasExplicitStrengths
            ? scorecardData!.strengths!
            : isLowOrIncomplete
                ? ["No clear strengths demonstrated in the submitted responses."]
                : ["Clear foundational reasoning and structured explanation."]
    ).slice(0, 3);

    const improvements = (
        scorecardData?.improvements?.length
            ? scorecardData.improvements
            : isLowOrIncomplete
                ? ["Complete all 6 rounds for a comprehensive signal."]
                : ["Sharpen edge-case checks and complexity breakdown."]
    ).slice(0, 3);

    const reviews = scorecardData?.question_reviews || [];

    return (
        <div className="max-w-3xl mx-auto pb-12 space-y-4 animate-fade-in">
            {/* Minimal Summary Card */}
            <div className="rounded-2xl border border-white/[0.08] bg-[#0F172A] p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1.5 max-w-xl">
                        <div className="text-xs font-medium text-blue-400">
                            {companyName || "Target Company"} · {role}
                        </div>
                        <h1 className="text-xl sm:text-2xl font-display font-bold text-slate-100">
                            Interview Scorecard
                        </h1>
                        {scorecardData?.executive_summary && (
                            <p className="text-sm text-slate-300 leading-relaxed">
                                {scorecardData.executive_summary}
                            </p>
                        )}
                    </div>

                    <div className="flex flex-col items-end gap-2 shrink-0">
                        <div className="flex items-baseline gap-1">
                            <span className="text-3xl font-extrabold text-slate-100 tabular-nums">
                                {finalScore}
                            </span>
                            <span className="text-sm font-semibold text-slate-400">/ 100</span>
                        </div>
                        <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-semibold ${getVerdictClasses(verdict)}`}>
                            <ShieldCheck size={13} />
                            <span>{verdict}</span>
                        </span>
                    </div>
                </div>

                {/* Minimal Action Bar */}
                <div className="pt-4 border-t border-white/[0.06] flex flex-wrap items-center gap-2.5">
                    <button
                        type="button"
                        onClick={onRetake}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold transition-colors cursor-pointer"
                    >
                        <RotateCcw size={13} />
                        <span>New Interview</span>
                    </button>
                    <button
                        type="button"
                        onClick={onViewHistory}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-slate-800/80 hover:bg-slate-700/80 border border-white/[0.08] text-slate-200 text-xs font-medium transition-colors cursor-pointer"
                    >
                        <History size={13} />
                        <span>Past Sessions</span>
                    </button>
                </div>
            </div>

            {/* Minimal Category Strip */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {categories.map((cat) => (
                    <div
                        key={cat.label}
                        className="rounded-xl border border-white/[0.07] bg-[#0F172A]/80 px-4 py-3 space-y-2"
                    >
                        <div className="flex items-center justify-between gap-2">
                            <span className="text-xs text-slate-400 font-medium">{cat.label}</span>
                            {cat.score !== null ? (
                                <span className="text-sm font-bold text-slate-100 tabular-nums">{cat.score}%</span>
                            ) : (
                                <span className="text-[11px] font-medium text-slate-500">Not Assessed</span>
                            )}
                        </div>
                        <div
                            role="progressbar"
                            aria-label={`${cat.label} score`}
                            aria-valuenow={cat.score ?? 0}
                            aria-valuemin={0}
                            aria-valuemax={100}
                            className="w-full h-1.5 rounded-full bg-slate-800 overflow-hidden"
                        >
                            <div
                                className={`h-full rounded-full ${cat.score !== null ? cat.bar : "bg-slate-700"}`}
                                style={{ width: `${cat.score ?? 0}%` }}
                            />
                        </div>
                    </div>
                ))}
            </div>

            {/* Compact Strengths & Focus Areas */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.03] p-4 space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-emerald-300">
                        <CheckCircle2 size={14} />
                        <span>Strengths</span>
                    </div>
                    <ul className={`space-y-1.5 text-xs leading-relaxed ${hasExplicitStrengths ? "text-slate-300" : "text-slate-400"}`}>
                        {strengths.map((item, idx) => (
                            <li key={idx} className="flex items-start gap-2">
                                <span className={`${hasExplicitStrengths ? "text-emerald-400" : "text-slate-500"} mt-0.5`}>•</span>
                                <span>{item}</span>
                            </li>
                        ))}
                    </ul>
                </div>

                <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.03] p-4 space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-amber-300">
                        <AlertCircle size={14} />
                        <span>Areas to Improve</span>
                    </div>
                    <ul className="space-y-1.5 text-xs text-slate-300 leading-relaxed">
                        {improvements.map((item, idx) => (
                            <li key={idx} className="flex items-start gap-2">
                                <span className="text-amber-400 mt-0.5">•</span>
                                <span>{item}</span>
                            </li>
                        ))}
                    </ul>
                </div>
            </div>

            {/* Actionable Next-Step Advice */}
            {Array.isArray(scorecardData?.advice) && scorecardData.advice.length > 0 && (
                <div className="rounded-xl border border-blue-500/20 bg-blue-500/[0.03] p-4 space-y-2.5">
                    <div className="flex items-center gap-2 text-xs font-semibold text-blue-300">
                        <Lightbulb size={14} />
                        <span>Targeted Next-Step Advice</span>
                    </div>
                    <ul className="space-y-1.5 text-xs text-slate-300 leading-relaxed">
                        {scorecardData.advice.map((item, idx) => (
                            <li key={idx} className="flex items-start gap-2">
                                <span className="text-blue-400 mt-0.5">•</span>
                                <span>{item}</span>
                            </li>
                        ))}
                    </ul>
                </div>
            )}

            {/* Compact Question Review (Collapsed by Default) */}
            {reviews.length > 0 ? (
                <div className="rounded-xl border border-white/[0.07] bg-[#0F172A]/80 divide-y divide-white/[0.06] overflow-hidden">
                    <div className="px-4 py-3 text-xs font-semibold text-slate-300">
                        Question Breakdown
                    </div>
                    {reviews.map((qr) => {
                        const isOpen = !!openQuestions[qr.question_number];
                        return (
                            <div key={qr.question_number}>
                                <button
                                    type="button"
                                    aria-expanded={isOpen}
                                    onClick={() => toggleQuestion(qr.question_number)}
                                    className="w-full px-4 py-3 flex items-center justify-between gap-3 text-left hover:bg-white/[0.02] transition-colors cursor-pointer"
                                >
                                    <div className="flex items-center gap-2.5 min-w-0">
                                        <span className="text-[11px] font-bold px-2 py-0.5 rounded bg-blue-500/15 text-blue-300 shrink-0">
                                            Q{qr.question_number}
                                        </span>
                                        <span className="text-xs sm:text-sm text-slate-200 truncate">
                                            {qr.question || `Question ${qr.question_number}`}
                                        </span>
                                    </div>
                                    <div className="flex items-center gap-2 shrink-0">
                                        <span className="text-xs font-semibold text-slate-400 tabular-nums">
                                            {qr.score}%
                                        </span>
                                        {isOpen ? (
                                            <ChevronUp size={14} className="text-slate-400" />
                                        ) : (
                                            <ChevronDown size={14} className="text-slate-400" />
                                        )}
                                    </div>
                                </button>

                                {isOpen && (
                                    <div className="px-4 pb-4 pt-1 space-y-2.5 text-xs text-slate-300 leading-relaxed bg-[#090D16]/60">
                                        {qr.candidate_takeaway && (
                                            <p>{qr.candidate_takeaway}</p>
                                        )}
                                        {qr.gold_standard_answer && (
                                            <div className="p-3 rounded-lg bg-[#0F172A] border border-white/[0.06] text-slate-200">
                                                <div className="text-[11px] font-semibold text-blue-300 mb-1">
                                                    Suggested Approach
                                                </div>
                                                <div className="markdown-content text-xs text-slate-200 leading-relaxed">
                                                    <ReactMarkdown>{qr.gold_standard_answer}</ReactMarkdown>
                                                </div>
                                            </div>
                                        )}
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </div>
            ) : rawFeedback ? (
                <div className="rounded-xl border border-white/[0.07] bg-[#0F172A]/80 p-4 markdown-content text-xs text-slate-300 leading-relaxed">
                    <ReactMarkdown>{rawFeedback}</ReactMarkdown>
                </div>
            ) : null}
        </div>
    );
}
