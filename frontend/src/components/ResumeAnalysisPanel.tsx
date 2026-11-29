"use client";

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
    Sparkles,
    AlertTriangle,
    Trophy,
    TrendingUp,
    Clock,
    ChevronDown,
    Target,
    CheckCircle2,
    Briefcase,
    Check,
    Copy,
    Layers,
    ArrowRight,
} from "lucide-react";
import type { ResumeAnalysis } from "@/types";
import { toast } from "react-hot-toast";

interface Props {
    analysis: ResumeAnalysis;
    filename: string;
}

const CLIENT_EQUIVALENTS: Record<string, string[]> = {
    "restful apis": ["rest api", "rest apis", "restful api", "fastapi", "django", "flask", "spring boot", "express.js"],
    "rest api": ["rest api", "rest apis", "restful api", "restful apis", "fastapi", "django", "flask", "spring boot"],
    "tailwind css": ["tailwindcss", "tailwind css"],
    "javascript (es6+)": ["javascript", "javascript (es6+)"],
    "linux cli": ["linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash"],
    "linux": ["linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash"],
    "linux systems": ["linux", "linux cli", "linux commands", "linux terminal", "linux systems", "bash"],
    "ci/cd": ["ci/cd", "cicd", "github actions", "gitlab ci/cd", "jenkins"],
    "gitlab ci/cd": ["ci/cd", "cicd", "github actions", "gitlab ci/cd", "jenkins"],
    "sql": ["sql", "postgresql", "mysql", "sqlite", "mariadb"],
    "nosql": ["nosql", "nosql databases", "mongodb", "redis", "dynamodb", "cassandra", "elasticsearch"],
    "nosql databases": ["nosql", "nosql databases", "mongodb", "redis", "dynamodb", "cassandra", "elasticsearch"],
    "git": ["git", "github", "gitlab"],
    "automated testing": ["pytest", "jest", "playwright", "selenium", "cypress", "unit testing", "automated testing", "test automation", "ci/cd"],
    "test automation": ["pytest", "jest", "playwright", "selenium", "cypress", "unit testing", "automated testing", "test automation", "ci/cd"],
    "asynchronous programming": ["asynchronous programming", "asyncio", "fastapi", "node.js", "multi-agent systems", "langgraph"],
    "concurrency & multithreading": ["concurrency & multithreading", "multithreading", "concurrency", "asynchronous programming", "asyncio", "goroutines"],
    "distributed systems": ["distributed systems", "microservices architecture", "apache kafka", "rabbitmq", "kubernetes"],
    "object-oriented programming": ["object-oriented programming", "oop", "java", "c++"],
    "rag systems": ["rag", "rag systems"],
    "fine-tuning (peft/lora)": ["model fine-tuning", "fine-tuning", "lora", "peft"],
    "vector databases (pinecone/milvus/chroma)": ["vector databases", "faiss", "pinecone", "milvus", "chroma", "chromadb", "qdrant"],
    "prometheus & grafana": ["prometheus", "grafana"],
    "pandas & numpy": ["pandas", "numpy"],
    "big data (spark)": ["apache spark", "pyspark"],
    "state management": ["state management", "redux", "zustand"],
    "aws sagemaker": ["aws sagemaker"],
    "python (pandas/matplotlib)": ["python", "pandas"],
    "scientific computing (numpy/scipy)": ["numpy", "scipy", "python"],
    "computer vision basics": ["computer vision", "opencv"],
    "kubernetes": ["kubernetes", "k8s", "kubectl"],
    "kubernetes cli (kubectl)": ["kubernetes", "k8s", "kubectl"],
    "docker": ["docker", "docker desktop"],
};

function gapCanonicalKey(gap: string): string {
    const noParens = gap.toLowerCase().replace(/\([^)]*\)/g, " ");
    return noParens
        .replace(/\b(?:experience|proficiency|knowledge|familiarity|skills?|implementation|fundamentals?|expertise|missing)\b/g, " ")
        .replace(/\s+/g, " ")
        .trim()
        .replace(/\b(?:databases?|frameworks?|tools?|concepts?)\s*$/g, "")
        .trim();
}

const TRIVIAL_IDES = new Set(["vs code", "visual studio code", "intellij idea", "intellij", "pycharm", "eclipse"]);

function isBenchmarkMatched(
    item: string,
    candidateSkillsLower: Set<string>,
    backendMatchedList?: string[]
): boolean {
    const low = item.trim().toLowerCase();
    if (backendMatchedList?.some((m) => m.toLowerCase() === low)) {
        return true;
    }

    const candidates = [low];
    if (!(low in CLIENT_EQUIVALENTS)) {
        for (const match of low.matchAll(/\(([^)]+)\)/g)) {
            for (const part of match[1].split(/[,/]/)) {
                const clean = part.trim();
                if (clean.length >= 2 && clean !== "es6+" && clean !== "basics" && clean !== "advanced") {
                    candidates.push(clean);
                }
            }
        }
        const base = low.replace(/\([^)]*\)/g, " ").replace(/\s+/g, " ").trim();
        if (base && base !== low) {
            candidates.push(base);
        }
        if (base.startsWith("ci/cd ") || base.includes(" ci/cd")) {
            candidates.push("ci/cd");
        }
        const safeProtected = base
            .replace(/ci\/cd/g, "__cicd__")
            .replace(/ui\/ux/g, "__uiux__")
            .replace(/tcp\/ip/g, "__tcpip__");
        if (safeProtected.includes("/")) {
            for (const seg of safeProtected.split("/")) {
                const cleanSeg = seg
                    .replace(/__cicd__/g, "ci/cd")
                    .replace(/__uiux__/g, "ui/ux")
                    .replace(/__tcpip__/g, "tcp/ip")
                    .replace(/\s+(?:scripting|expert|infrastructure|api design)$/g, "")
                    .trim();
                if (cleanSeg.length >= 2) {
                    candidates.push(cleanSeg);
                }
            }
        }
    }

    for (const c of candidates) {
        if (candidateSkillsLower.has(c)) {
            return true;
        }
        const equivalents = CLIENT_EQUIVALENTS[c] || [];
        if (equivalents.some((eq) => candidateSkillsLower.has(eq))) {
            return true;
        }
    }
    return false;
}

function dedupeStrings(items: string[]): string[] {
    const seen = new Set<string>();
    const out: string[] = [];
    for (const item of items) {
        const clean = item.trim();
        const key = clean.toLowerCase();
        if (clean && !seen.has(key)) {
            seen.add(key);
            out.push(clean);
        }
    }
    return out;
}

function safeBreakdownValue(bd: Record<string, number> | undefined, key: string): number {
    if (!bd) return 0;
    const val = Number(bd[key]);
    return Number.isFinite(val) ? val : 0;
}

function scoreTone(score: number | undefined): { label: string; color: string; bg: string; border: string } {
    if (typeof score !== "number") {
        return { label: "Not Scored", color: "var(--fg-muted)", bg: "var(--bg-surface)", border: "var(--border-subtle)" };
    }
    if (score >= 80) {
        return { label: "Strong ATS Fit", color: "var(--accent-emerald)", bg: "rgba(16,185,129,0.12)", border: "rgba(16,185,129,0.35)" };
    }
    if (score >= 60) {
        return { label: "Competitive — Polish Impact", color: "var(--accent-amber)", bg: "rgba(245,158,11,0.12)", border: "rgba(245,158,11,0.35)" };
    }
    return { label: "Needs Core Role Alignment", color: "var(--accent-rose)", bg: "rgba(239,68,68,0.12)", border: "rgba(239,68,68,0.35)" };
}

function renderTextWithPlaceholders(text: string) {
    const parts = text.split(/(\[[^\]]+\])/g);
    return parts.map((part, idx) =>
        part.startsWith("[") && part.endsWith("]") ? (
            <span
                key={idx}
                style={{
                    color: "var(--accent-amber)",
                    background: "rgba(245,158,11,0.14)",
                    padding: "1px 5px",
                    borderRadius: "4px",
                    fontWeight: 600,
                }}
                title="Replace with your verified measurement"
            >
                {part}
            </span>
        ) : (
            <span key={idx}>{part}</span>
        )
    );
}

function BreakdownBar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
    const pct = max > 0 ? Math.min(100, Math.round((value / max) * 100)) : 0;
    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "5px" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "12.5px" }}>
                <span style={{ color: "var(--fg-secondary)", fontWeight: 500 }}>{label}</span>
                <span style={{ color: "var(--fg-muted)", fontWeight: 600 }}>
                    {value}/{max} ({pct}%)
                </span>
            </div>
            <div style={{ height: "6px", borderRadius: "999px", background: "var(--border-subtle)", overflow: "hidden" }}>
                <div
                    style={{
                        height: "100%",
                        width: `${pct}%`,
                        background: color,
                        borderRadius: "999px",
                        transition: "width 0.7s cubic-bezier(0.4, 0, 0.2, 1)",
                    }}
                />
            </div>
        </div>
    );
}

export default function ResumeAnalysisPanel({ analysis, filename }: Props) {
    const [expanded, setExpanded] = useState(true);
    const [copiedPitch, setCopiedPitch] = useState(false);
    const [copiedBulletIdx, setCopiedBulletIdx] = useState<number | null>(null);

    const {
        technical_skills = [],
        soft_skills = [],
        years_of_experience = 0,
        experience_breakdown = [],
        top_strengths = [],
        skill_gaps = [],
        ats_score,
        ats_score_breakdown,
        rag_benchmarks,
        bullet_improvements = [],
        prioritized_gaps,
        recruiter_pitch,
    } = analysis || {};

    const cleanTechSkills = dedupeStrings(technical_skills);
    const cleanSoftSkills = dedupeStrings(soft_skills);
    const skillsLower = new Set(cleanTechSkills.map((s) => s.toLowerCase()));

    const bdKeywords = safeBreakdownValue(ats_score_breakdown, "keywords");
    const bdAchievements = safeBreakdownValue(ats_score_breakdown, "achievements");
    const bdActionVerbs = safeBreakdownValue(ats_score_breakdown, "action_verbs");
    const bdFormatting = safeBreakdownValue(ats_score_breakdown, "formatting_and_length");

    const filteredToolchain = rag_benchmarks
        ? rag_benchmarks.common_toolchain.filter((t) => !TRIVIAL_IDES.has(t.trim().toLowerCase()))
        : [];

    const goldMatchedCount = rag_benchmarks
        ? rag_benchmarks.gold_standard_skills.filter((s) =>
            isBenchmarkMatched(s, skillsLower, rag_benchmarks.matched_gold_skills)
        ).length
        : 0;
    const goldTotal = rag_benchmarks ? rag_benchmarks.gold_standard_skills.length : 0;
    const skillMatchPercent =
        typeof rag_benchmarks?.skills_match_rate === "number"
            ? rag_benchmarks.skills_match_rate
            : goldTotal > 0
                ? Math.round((goldMatchedCount / goldTotal) * 100)
                : 0;

    // Combine prioritized_gaps + remaining skill_gaps without duplicating core concepts across tiers
    const seenGapKeys = new Set<string>();
    const takeUniqueGaps = (items: string[]): string[] => {
        const out: string[] = [];
        for (const item of items) {
            const clean = item.trim();
            if (!clean || TRIVIAL_IDES.has(clean.toLowerCase()) || isBenchmarkMatched(clean, skillsLower)) {
                continue;
            }
            const key = gapCanonicalKey(clean) || clean.toLowerCase();
            if (!seenGapKeys.has(key)) {
                seenGapKeys.add(key);
                out.push(clean);
            }
        }
        return out;
    };

    const criticalGaps = takeUniqueGaps(prioritized_gaps?.critical || []);
    const differentiatorGaps = takeUniqueGaps(prioritized_gaps?.differentiators || []);
    const bonusGaps = takeUniqueGaps([...(prioritized_gaps?.bonus || []), ...skill_gaps]);

    const tone = scoreTone(ats_score);
    const expLabel =
        years_of_experience <= 0
            ? "Fresher / Entry-Level"
            : years_of_experience < 1
                ? `${Math.round(years_of_experience * 12)} mos experience`
                : `${years_of_experience} yrs experience`;

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
            {/* Compact Header Bar */}
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "12px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                    <div
                        style={{
                            width: "38px",
                            height: "38px",
                            borderRadius: "10px",
                            background: "rgba(59,130,246,0.14)",
                            border: "1px solid rgba(59,130,246,0.3)",
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "center",
                            flexShrink: 0,
                        }}
                    >
                        <Sparkles size={17} color="var(--brand-light)" />
                    </div>
                    <div>
                        <h2 className="font-display" style={{ fontSize: "1.1rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                            {filename}
                        </h2>
                        <p style={{ fontSize: "12px", color: "var(--fg-muted)" }}>
                            {expLabel} · {cleanTechSkills.length} technical &amp; {cleanSoftSkills.length} soft skills
                        </p>
                    </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                    <div
                        style={{
                            padding: "6px 14px",
                            borderRadius: "999px",
                            background: tone.bg,
                            border: `1px solid ${tone.border}`,
                            fontSize: "13px",
                            fontWeight: 700,
                            color: tone.color,
                        }}
                    >
                        ATS Score: {ats_score ?? "N/A"}/100 · {tone.label}
                    </div>
                    <button
                        onClick={() => setExpanded((v) => !v)}
                        className="btn btn-ghost"
                        style={{ gap: "6px", fontSize: "12.5px", padding: "6px 12px" }}
                    >
                        {expanded ? "Collapse" : "Expand"}
                        <ChevronDown
                            size={14}
                            style={{ transform: expanded ? "rotate(180deg)" : "rotate(0deg)", transition: "transform 0.25s ease" }}
                        />
                    </button>
                </div>
            </div>

            {expanded && (
                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                    {/* BAND 1: Executive Overview (Score Breakdown + Experience & Snapshot) */}
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "16px" }}>
                        {ats_score_breakdown && (
                            <div className="glass" style={{ padding: "22px", borderRadius: "14px", display: "flex", flexDirection: "column", gap: "14px" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                    <TrendingUp size={16} color="var(--accent-emerald)" />
                                    <h3 className="font-display" style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                        ATS Score Breakdown
                                    </h3>
                                </div>
                                <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                                    <BreakdownBar label="Keywords & Core Skills" value={bdKeywords} max={35} color="var(--accent-emerald)" />
                                    <BreakdownBar label="Quantified Achievements" value={bdAchievements} max={30} color="var(--accent-amber)" />
                                    <BreakdownBar label="Action Verbs" value={bdActionVerbs} max={20} color="var(--brand)" />
                                    <BreakdownBar label="Formatting & Length" value={bdFormatting} max={15} color="var(--accent-purple)" />
                                </div>
                            </div>
                        )}

                        <div className="glass" style={{ padding: "22px", borderRadius: "14px", display: "flex", flexDirection: "column", gap: "14px", justifyContent: "space-between" }}>
                            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                    <Clock size={16} color="var(--accent-cyan)" />
                                    <h3 className="font-display" style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                        Experience &amp; Profile Snapshot
                                    </h3>
                                </div>
                                {rag_benchmarks && (
                                    <span
                                        style={{
                                            fontSize: "11.5px",
                                            fontWeight: 700,
                                            padding: "3px 10px",
                                            borderRadius: "999px",
                                            color: skillMatchPercent >= 70 ? "var(--accent-emerald)" : skillMatchPercent >= 45 ? "var(--accent-amber)" : "var(--accent-rose)",
                                            background: "rgba(255,255,255,0.04)",
                                            border: "1px solid var(--border-subtle)",
                                        }}
                                    >
                                        Role Fit: {skillMatchPercent}%
                                    </span>
                                )}
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "10px" }}>
                                <div style={{ padding: "12px", borderRadius: "10px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", textAlign: "center" }}>
                                    <div className="font-display" style={{ fontSize: "1.6rem", fontWeight: 800, color: "var(--accent-cyan)" }}>
                                        {years_of_experience <= 0 ? "0" : years_of_experience < 1 ? Math.round(years_of_experience * 12) : years_of_experience}
                                    </div>
                                    <div style={{ fontSize: "11px", color: "var(--fg-muted)" }}>
                                        {years_of_experience <= 0 ? "Fresher" : years_of_experience < 1 ? "Months Exp" : "Years Exp"}
                                    </div>
                                </div>
                                <div style={{ padding: "12px", borderRadius: "10px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", textAlign: "center" }}>
                                    <div className="font-display" style={{ fontSize: "1.6rem", fontWeight: 800, color: "var(--brand-light)" }}>
                                        {cleanTechSkills.length}
                                    </div>
                                    <div style={{ fontSize: "11px", color: "var(--fg-muted)" }}>Tech Skills</div>
                                </div>
                                <div style={{ padding: "12px", borderRadius: "10px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", textAlign: "center" }}>
                                    <div className="font-display" style={{ fontSize: "1.6rem", fontWeight: 800, color: "var(--accent-purple)" }}>
                                        {cleanSoftSkills.length}
                                    </div>
                                    <div style={{ fontSize: "11px", color: "var(--fg-muted)" }}>Soft Skills</div>
                                </div>
                            </div>

                            {experience_breakdown && experience_breakdown.length > 0 && (
                                <div style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: "10px", display: "flex", flexDirection: "column", gap: "6px" }}>
                                    {experience_breakdown.slice(0, 3).map((exp, idx) => (
                                        <p key={idx} style={{ fontSize: "12px", color: "var(--fg-secondary)", lineHeight: 1.4 }}>
                                            • {exp}
                                        </p>
                                    ))}
                                </div>
                            )}
                        </div>
                    </div>

                    {/* BAND 2: Target Role Alignment & Prioritized Missing Gaps (Unified — Zero Duplication) */}
                    {(rag_benchmarks || criticalGaps.length > 0 || differentiatorGaps.length > 0 || bonusGaps.length > 0) && (
                        <div className="glass" style={{ padding: "24px", borderRadius: "16px", display: "flex", flexDirection: "column", gap: "20px" }}>
                            {rag_benchmarks && (
                                <>
                                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px", borderBottom: "1px solid var(--border-subtle)", paddingBottom: "14px" }}>
                                        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                                            <Target size={18} color="var(--accent-purple)" />
                                            <div>
                                                <h3 className="font-display" style={{ fontSize: "1rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                                    Target Role Benchmark &amp; Gap Alignment
                                                </h3>
                                                <p style={{ fontSize: "12px", color: "var(--fg-muted)" }}>
                                                    Alias-aware comparison against industry expectations ({goldMatchedCount}/{goldTotal} core skills matched)
                                                </p>
                                            </div>
                                        </div>
                                        <span
                                            className="font-display"
                                            style={{
                                                fontSize: "1.2rem",
                                                fontWeight: 800,
                                                color: skillMatchPercent >= 70 ? "var(--accent-emerald)" : skillMatchPercent >= 45 ? "var(--accent-amber)" : "var(--accent-rose)",
                                            }}
                                        >
                                            {skillMatchPercent}% Match
                                        </span>
                                    </div>

                                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "16px" }}>
                                        <div>
                                            <h4 style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--fg-secondary)", marginBottom: "8px", display: "flex", alignItems: "center", gap: "6px" }}>
                                                <CheckCircle2 size={14} color="var(--accent-emerald)" /> Core Skills
                                            </h4>
                                            <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                                {rag_benchmarks.gold_standard_skills.map((skill) => {
                                                    const matched = isBenchmarkMatched(skill, skillsLower, rag_benchmarks.matched_gold_skills);
                                                    return (
                                                        <span
                                                            key={skill}
                                                            style={{
                                                                padding: "4px 10px",
                                                                borderRadius: "999px",
                                                                fontSize: "11.5px",
                                                                fontWeight: 500,
                                                                color: matched ? "var(--accent-emerald)" : "var(--fg-muted)",
                                                                background: matched ? "rgba(16,185,129,0.09)" : "var(--bg-surface)",
                                                                border: `1px solid ${matched ? "rgba(16,185,129,0.3)" : "var(--border-subtle)"}`,
                                                            }}
                                                        >
                                                            {matched ? "✓" : "○"} {skill}
                                                        </span>
                                                    );
                                                })}
                                            </div>
                                        </div>

                                        <div>
                                            <h4 style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--fg-secondary)", marginBottom: "8px" }}>
                                                Core Concepts
                                            </h4>
                                            <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                                {rag_benchmarks.core_concepts.map((concept) => {
                                                    const matched = isBenchmarkMatched(concept, skillsLower, rag_benchmarks.matched_core_concepts);
                                                    return (
                                                        <span
                                                            key={concept}
                                                            style={{
                                                                padding: "4px 10px",
                                                                borderRadius: "999px",
                                                                fontSize: "11.5px",
                                                                fontWeight: 500,
                                                                color: matched ? "var(--brand-light)" : "var(--fg-muted)",
                                                                background: matched ? "rgba(59,130,246,0.09)" : "var(--bg-surface)",
                                                                border: `1px solid ${matched ? "rgba(59,130,246,0.3)" : "var(--border-subtle)"}`,
                                                            }}
                                                        >
                                                            {matched ? "✓" : "○"} {concept}
                                                        </span>
                                                    );
                                                })}
                                            </div>
                                        </div>

                                        <div>
                                            <h4 style={{ fontSize: "12.5px", fontWeight: 600, color: "var(--fg-secondary)", marginBottom: "8px" }}>
                                                Ecosystem Tooling
                                            </h4>
                                            <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                                {filteredToolchain.map((tool) => {
                                                    const matched = isBenchmarkMatched(tool, skillsLower, rag_benchmarks.matched_toolchain);
                                                    return (
                                                        <span
                                                            key={tool}
                                                            style={{
                                                                padding: "4px 10px",
                                                                borderRadius: "999px",
                                                                fontSize: "11.5px",
                                                                fontWeight: 500,
                                                                color: matched ? "var(--accent-cyan)" : "var(--fg-muted)",
                                                                background: matched ? "rgba(6,182,212,0.09)" : "var(--bg-surface)",
                                                                border: `1px solid ${matched ? "rgba(6,182,212,0.3)" : "var(--border-subtle)"}`,
                                                            }}
                                                        >
                                                            {matched ? "✓" : "○"} {tool}
                                                        </span>
                                                    );
                                                })}
                                            </div>
                                        </div>
                                    </div>

                                    {rag_benchmarks.experience_benchmarks && (
                                        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: "12px", borderTop: "1px solid var(--border-subtle)", paddingTop: "14px" }}>
                                            <div style={{ padding: "12px 14px", borderRadius: "10px", background: years_of_experience < 3 ? "rgba(59,130,246,0.06)" : "var(--bg-surface)", border: `1px solid ${years_of_experience < 3 ? "rgba(59,130,246,0.3)" : "var(--border-subtle)"}` }}>
                                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                                                    <span style={{ fontSize: "12px", fontWeight: 700, color: years_of_experience < 3 ? "var(--brand-light)" : "var(--fg-muted)", display: "flex", alignItems: "center", gap: "5px" }}>
                                                        <Briefcase size={12} /> Junior Level Bar
                                                    </span>
                                                    {years_of_experience < 3 && (
                                                        <span style={{ fontSize: "10px", fontWeight: 700, color: "var(--brand-light)", background: "rgba(59,130,246,0.16)", padding: "2px 7px", borderRadius: "999px" }}>Your Bracket</span>
                                                    )}
                                                </div>
                                                <p style={{ fontSize: "12px", color: "var(--fg-secondary)", lineHeight: 1.45 }}>{rag_benchmarks.experience_benchmarks.junior}</p>
                                            </div>
                                            <div style={{ padding: "12px 14px", borderRadius: "10px", background: years_of_experience >= 3 ? "rgba(139,92,246,0.06)" : "var(--bg-surface)", border: `1px solid ${years_of_experience >= 3 ? "rgba(139,92,246,0.3)" : "var(--border-subtle)"}` }}>
                                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                                                    <span style={{ fontSize: "12px", fontWeight: 700, color: years_of_experience >= 3 ? "var(--accent-purple)" : "var(--fg-muted)", display: "flex", alignItems: "center", gap: "5px" }}>
                                                        <Briefcase size={12} /> Senior Level Bar
                                                    </span>
                                                    {years_of_experience >= 3 && (
                                                        <span style={{ fontSize: "10px", fontWeight: 700, color: "var(--accent-purple)", background: "rgba(139,92,246,0.16)", padding: "2px 7px", borderRadius: "999px" }}>Your Bracket</span>
                                                    )}
                                                </div>
                                                <p style={{ fontSize: "12px", color: "var(--fg-secondary)", lineHeight: 1.45 }}>{rag_benchmarks.experience_benchmarks.senior}</p>
                                            </div>
                                        </div>
                                    )}
                                </>
                            )}

                            {/* Unified Prioritized Missing Gaps */}
                            <div style={{ borderTop: rag_benchmarks ? "1px solid var(--border-subtle)" : "none", paddingTop: rag_benchmarks ? "16px" : 0 }}>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "12px" }}>
                                    <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                        <AlertTriangle size={15} color="var(--accent-rose)" />
                                        <h4 className="font-display" style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                            Priority Gaps to Close Next
                                        </h4>
                                    </div>
                                    <Link
                                        to="/dashboard/roadmap"
                                        style={{ fontSize: "12px", fontWeight: 600, color: "var(--brand-light)", display: "inline-flex", alignItems: "center", gap: "4px" }}
                                    >
                                        Generate Study Roadmap <ArrowRight size={13} />
                                    </Link>
                                </div>

                                {criticalGaps.length === 0 && differentiatorGaps.length === 0 && bonusGaps.length === 0 ? (
                                    <p style={{ fontSize: "12.5px", color: "var(--accent-emerald)" }}>
                                        Strong alignment — no major gaps detected for this role.
                                    </p>
                                ) : (
                                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "12px" }}>
                                        <div style={{ padding: "12px 14px", borderRadius: "10px", background: "rgba(239,68,68,0.06)", border: "1px solid rgba(239,68,68,0.22)" }}>
                                            <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--accent-rose)", textTransform: "uppercase" }}>Must-Have First</span>
                                            <ul style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "6px" }}>
                                                {criticalGaps.length ? criticalGaps.map((g) => (
                                                    <li key={g} style={{ fontSize: "12.5px", color: "var(--fg-primary)" }}>• {g}</li>
                                                )) : <li style={{ fontSize: "12px", color: "var(--fg-muted)" }}>None flagged</li>}
                                            </ul>
                                        </div>

                                        <div style={{ padding: "12px 14px", borderRadius: "10px", background: "rgba(245,158,11,0.06)", border: "1px solid rgba(245,158,11,0.22)" }}>
                                            <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--accent-amber)", textTransform: "uppercase" }}>High-Impact Additions</span>
                                            <ul style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "6px" }}>
                                                {differentiatorGaps.length ? differentiatorGaps.map((g) => (
                                                    <li key={g} style={{ fontSize: "12.5px", color: "var(--fg-primary)" }}>• {g}</li>
                                                )) : <li style={{ fontSize: "12px", color: "var(--fg-muted)" }}>None flagged</li>}
                                            </ul>
                                        </div>

                                        <div style={{ padding: "12px 14px", borderRadius: "10px", background: "rgba(59,130,246,0.06)", border: "1px solid rgba(59,130,246,0.22)" }}>
                                            <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--brand-light)", textTransform: "uppercase" }}>Stretch &amp; Scale</span>
                                            <ul style={{ marginTop: "8px", display: "flex", flexDirection: "column", gap: "6px" }}>
                                                {bonusGaps.length ? bonusGaps.slice(0, 4).map((g) => (
                                                    <li key={g} style={{ fontSize: "12.5px", color: "var(--fg-primary)" }}>• {g}</li>
                                                )) : <li style={{ fontSize: "12px", color: "var(--fg-muted)" }}>None flagged</li>}
                                            </ul>
                                        </div>
                                    </div>
                                )}
                            </div>
                        </div>
                    )}

                    {/* BAND 3: Bullet Upgrades + Strengths & Elevator Pitch */}
                    {bullet_improvements.length > 0 && (
                        <div className="glass" style={{ padding: "24px", borderRadius: "16px", display: "flex", flexDirection: "column", gap: "14px" }}>
                            <div>
                                <h3 className="font-display" style={{ fontSize: "1rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                    Resume Bullet Upgrades (Google XYZ Format)
                                </h3>
                                <p style={{ fontSize: "12px", color: "var(--fg-muted)" }}>
                                    Preserves your verified numbers — replace any highlighted [placeholders] with your true measurements before pasting.
                                </p>
                            </div>
                            <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                                {bullet_improvements.map((b, i) => (
                                    <div key={i} style={{ padding: "14px 16px", borderRadius: "12px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", display: "flex", flexDirection: "column", gap: "10px" }}>
                                        <div>
                                            <span style={{ fontSize: "10.5px", fontWeight: 700, color: "var(--fg-muted)", textTransform: "uppercase" }}>Original</span>
                                            <p style={{ fontSize: "12.5px", color: "var(--fg-muted)", marginTop: "2px", lineHeight: 1.45 }}>"{b.original}"</p>
                                        </div>
                                        <div style={{ padding: "11px 13px", borderRadius: "8px", background: "rgba(16,185,129,0.06)", border: "1px solid rgba(16,185,129,0.22)" }}>
                                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "4px" }}>
                                                <span style={{ fontSize: "10.5px", fontWeight: 700, color: "var(--accent-emerald)", textTransform: "uppercase" }}>Upgraded Rewrite</span>
                                                <button
                                                    onClick={() => {
                                                        navigator.clipboard.writeText(b.improved);
                                                        setCopiedBulletIdx(i);
                                                        toast.success("Copied rewritten bullet!");
                                                        setTimeout(() => setCopiedBulletIdx(null), 2000);
                                                    }}
                                                    className="btn btn-ghost"
                                                    style={{ padding: "2px 8px", fontSize: "11px", height: "auto" }}
                                                >
                                                    {copiedBulletIdx === i ? <Check size={12} color="var(--accent-emerald)" /> : <Copy size={12} />}
                                                    {copiedBulletIdx === i ? "Copied" : "Copy"}
                                                </button>
                                            </div>
                                            <p style={{ fontSize: "13px", color: "var(--fg-primary)", fontWeight: 500, lineHeight: 1.5 }}>
                                                "{renderTextWithPlaceholders(b.improved)}"
                                            </p>
                                            {b.reason && (
                                                <p style={{ fontSize: "11.5px", color: "var(--fg-secondary)", marginTop: "6px" }}>
                                                    {b.reason}
                                                </p>
                                            )}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}

                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))", gap: "16px" }}>
                        {top_strengths.length > 0 && (
                            <div className="glass" style={{ padding: "22px", borderRadius: "14px", display: "flex", flexDirection: "column", gap: "12px" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                                    <Trophy size={16} color="var(--accent-amber)" />
                                    <h3 className="font-display" style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                        Verified Resume Strengths
                                    </h3>
                                </div>
                                <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                                    {top_strengths.map((s, i) => (
                                        <div key={i} style={{ fontSize: "12.5px", color: "var(--fg-secondary)", lineHeight: 1.45, display: "flex", gap: "8px" }}>
                                            <span style={{ fontWeight: 700, color: "var(--accent-amber)" }}>{i + 1}.</span>
                                            <span>{s}</span>
                                        </div>
                                    ))}
                                </div>
                            </div>
                        )}

                        {recruiter_pitch && (
                            <div className="glass" style={{ padding: "22px", borderRadius: "14px", display: "flex", flexDirection: "column", gap: "12px", justifyContent: "space-between" }}>
                                <div>
                                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "10px" }}>
                                        <span style={{ fontSize: "12.5px", fontWeight: 700, color: "var(--brand-light)", display: "flex", alignItems: "center", gap: "6px" }}>
                                            <Sparkles size={14} /> 30-Second Elevator Pitch
                                        </span>
                                        <button
                                            onClick={() => {
                                                navigator.clipboard.writeText(recruiter_pitch);
                                                setCopiedPitch(true);
                                                toast.success("Elevator pitch copied!");
                                                setTimeout(() => setCopiedPitch(false), 2000);
                                            }}
                                            className="btn btn-ghost"
                                            style={{ padding: "3px 9px", fontSize: "11.5px", height: "auto" }}
                                        >
                                            {copiedPitch ? <Check size={12} color="var(--accent-emerald)" /> : <Copy size={12} />}
                                            {copiedPitch ? "Copied" : "Copy"}
                                        </button>
                                    </div>
                                    <p style={{ fontSize: "13px", color: "var(--fg-secondary)", lineHeight: 1.55, fontStyle: "italic" }}>
                                        "{recruiter_pitch}"
                                    </p>
                                </div>
                            </div>
                        )}
                    </div>

                    {/* BAND 4: Deduplicated Verified Skill Inventory (No Fake Percentages) */}
                    <div className="glass" style={{ padding: "22px", borderRadius: "14px", display: "flex", flexDirection: "column", gap: "14px" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                            <Layers size={16} color="var(--accent-cyan)" />
                            <h3 className="font-display" style={{ fontSize: "0.95rem", fontWeight: 700, color: "var(--fg-primary)" }}>
                                Verified Skill Inventory
                            </h3>
                        </div>

                        {cleanTechSkills.length > 0 && (
                            <div style={{ display: "flex", flexWrap: "wrap", gap: "7px" }}>
                                {cleanTechSkills.map((skill) => (
                                    <span
                                        key={skill}
                                        style={{
                                            padding: "4px 11px",
                                            borderRadius: "999px",
                                            fontSize: "12px",
                                            fontWeight: 500,
                                            color: "var(--accent-cyan)",
                                            background: "rgba(6,182,212,0.08)",
                                            border: "1px solid rgba(6,182,212,0.22)",
                                        }}
                                    >
                                        {skill}
                                    </span>
                                ))}
                            </div>
                        )}

                        {cleanSoftSkills.length > 0 && (
                            <div style={{ borderTop: "1px solid var(--border-subtle)", paddingTop: "12px" }}>
                                <p style={{ fontSize: "11px", color: "var(--fg-muted)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: "8px" }}>
                                    Leadership &amp; Soft Skills
                                </p>
                                <div style={{ display: "flex", flexWrap: "wrap", gap: "7px" }}>
                                    {cleanSoftSkills.map((skill) => (
                                        <span
                                            key={skill}
                                            style={{
                                                padding: "4px 11px",
                                                borderRadius: "999px",
                                                fontSize: "12px",
                                                fontWeight: 500,
                                                color: "var(--accent-purple)",
                                                background: "rgba(139,92,246,0.09)",
                                                border: "1px solid rgba(139,92,246,0.22)",
                                            }}
                                        >
                                            {skill}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>
                </div>
            )}
        </div>
    );
}
