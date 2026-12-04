import React, { useEffect, useRef, useState } from "react";
import { FeaturedPostDraft, LinkedInStrategy } from "@/types";
import { Briefcase, Award, Zap, FileText, Check, Copy, Send, Sparkles, TrendingUp, Hash } from "lucide-react";
import ReactMarkdown from "react-markdown";
import { toast } from "react-hot-toast";

interface Props {
    strategy: LinkedInStrategy;
}

function resolvePostText(draft?: string | FeaturedPostDraft | null): string {
    if (!draft) return "";
    if (typeof draft === "string") return draft.trim();
    if (draft.full_formatted_post && draft.full_formatted_post.trim()) {
        return draft.full_formatted_post.trim();
    }
    return [
        draft.hook,
        draft.problem,
        draft.stack_and_architecture,
        draft.results_and_metrics,
        draft.call_to_action,
    ]
        .filter((part): part is string => Boolean(part && part.trim()))
        .join("\n\n");
}

export default function LinkedInPanel({ strategy }: Props) {
    const [selectedTemplate, setSelectedTemplate] = useState(0);
    const [copiedTemplate, setCopiedTemplate] = useState(false);
    const [copiedPost, setCopiedPost] = useState(false);
    const [copiedBio, setCopiedBio] = useState(false);
    const [copiedHeadlineIdx, setCopiedHeadlineIdx] = useState<number | null>(null);
    const timerRefs = useRef<Record<string, number | null>>({});

    useEffect(() => {
        setSelectedTemplate(0);
    }, [strategy]);

    useEffect(() => {
        return () => {
            Object.values(timerRefs.current).forEach((t) => {
                if (t !== null) window.clearTimeout(t);
            });
        };
    }, []);

    if (!strategy) return null;

    const outreachTemplates = Array.isArray(strategy.outreach_templates) ? strategy.outreach_templates : [];
    const currentTemplate = outreachTemplates[selectedTemplate] || outreachTemplates[0];
    const postDraft = strategy.featured_post_draft;
    const postDraftText = resolvePostText(postDraft);
    const isStructuredDraft = Boolean(
        postDraft &&
        typeof postDraft === "object" &&
        !postDraft.full_formatted_post &&
        (postDraft.hook || postDraft.problem || postDraft.stack_and_architecture || postDraft.results_and_metrics || postDraft.call_to_action)
    );
    const atsKeywords = Array.isArray(strategy.ats_keywords_to_inject) ? strategy.ats_keywords_to_inject : [];
    const searchTrends = Array.isArray(strategy.recruiter_search_trends) ? strategy.recruiter_search_trends : [];

    const copyWithFeedback = async (
        key: string,
        text: string,
        onDone: () => void,
        onReset: () => void,
        successMessage: string,
        duration = 2000
    ) => {
        try {
            await navigator.clipboard.writeText(text);
            onDone();
            toast.success(successMessage);
            const prevTimer = timerRefs.current[key];
            if (prevTimer !== null && prevTimer !== undefined) {
                window.clearTimeout(prevTimer);
            }
            timerRefs.current[key] = window.setTimeout(onReset, duration);
        } catch {
            toast.error("Clipboard access denied.");
        }
    };

    const copyHeadline = (text: string, idx: number) => {
        copyWithFeedback(
            "headline",
            text,
            () => setCopiedHeadlineIdx(idx),
            () => setCopiedHeadlineIdx(null),
            "Headline copied!",
            1800
        );
    };

    const copyOutreach = () => {
        if (!currentTemplate) return;
        const text = `Subject: ${currentTemplate.subject}\n\n${currentTemplate.message}`;
        copyWithFeedback(
            "template",
            text,
            () => setCopiedTemplate(true),
            () => setCopiedTemplate(false),
            "Outreach DM copied to clipboard!"
        );
    };

    const copyPost = () => {
        if (!postDraftText) return;
        copyWithFeedback(
            "post",
            postDraftText,
            () => setCopiedPost(true),
            () => setCopiedPost(false),
            "Viral post draft copied to clipboard!"
        );
    };

    const copyBio = () => {
        if (!strategy.about_section) return;
        copyWithFeedback(
            "bio",
            strategy.about_section,
            () => setCopiedBio(true),
            () => setCopiedBio(false),
            "About bio copied to clipboard!"
        );
    };

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "24px" }} className="animate-fade-up">
            {/* Headlines & Demanding Skills Grid */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 320px), 1fr))", gap: "24px" }}>
                {/* Headlines */}
                <div className="glass" style={{ padding: "28px", borderRadius: "var(--radius-xl)" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "12px", marginBottom: "20px" }}>
                        <div style={{ width: "36px", height: "36px", borderRadius: "var(--radius-lg)", background: "rgba(10,102,194,0.15)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                            <Briefcase size={18} color="#0a66c2" />
                        </div>
                        <h3 className="font-display" style={{ color: "var(--fg-primary)", fontSize: "1.1rem", fontWeight: 700 }}>Optimized Headlines</h3>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
                        {strategy.headlines?.map((h, i) => (
                            <div key={i} style={{ padding: "14px", borderRadius: "var(--radius-lg)", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", color: "var(--fg-primary)", fontSize: "0.9rem", lineHeight: 1.5, display: "flex", alignItems: "flex-start", justifyContent: "space-between", gap: "12px" }}>
                                <span>{h}</span>
                                <button
                                    type="button"
                                    onClick={() => copyHeadline(h, i)}
                                    title="Copy headline"
                                    aria-label={`Copy headline ${i + 1}`}
                                    className="btn btn-ghost btn-icon"
                                    style={{ width: "28px", height: "28px", padding: "4px", flexShrink: 0 }}
                                >
                                    {copiedHeadlineIdx === i ? <Check size={14} color="var(--accent-emerald)" /> : <Copy size={13} />}
                                </button>
                            </div>
                        ))}
                    </div>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
                    {/* Skills + ATS Keywords */}
                    <div className="glass" style={{ padding: "24px", borderRadius: "var(--radius-xl)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "14px" }}>
                            <Zap size={16} color="var(--accent-amber)" />
                            <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--fg-muted)" }}>High-Frequency Recruiter Skills</span>
                        </div>
                        <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
                            {strategy.demanding_skills?.map((s, i) => (
                                <span key={i} style={{ padding: "5px 12px", borderRadius: "100px", background: "rgba(245,158,11,0.1)", border: "1px solid rgba(245,158,11,0.25)", color: "var(--accent-amber)", fontSize: "0.8rem", fontWeight: 600 }}>
                                    {s}
                                </span>
                            ))}
                        </div>

                        {atsKeywords.length > 0 && (
                            <div style={{ marginTop: "18px", paddingTop: "16px", borderTop: "1px solid var(--border-subtle)" }}>
                                <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "10px" }}>
                                    <Hash size={14} color="var(--brand-light)" />
                                    <span style={{ fontSize: "0.78rem", fontWeight: 700, color: "var(--fg-muted)" }}>ATS Search Keywords to Inject</span>
                                </div>
                                <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                    {atsKeywords.map((kw, idx) => (
                                        <span key={idx} style={{ padding: "4px 10px", borderRadius: "100px", background: "rgba(59,130,246,0.1)", border: "1px solid rgba(59,130,246,0.25)", color: "var(--brand-light)", fontSize: "0.75rem", fontWeight: 600 }}>
                                            {kw}
                                        </span>
                                    ))}
                                </div>
                            </div>
                        )}
                    </div>

                    {/* Certs */}
                    <div className="glass" style={{ padding: "24px", borderRadius: "var(--radius-xl)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "14px" }}>
                            <Award size={16} color="var(--accent-emerald)" />
                            <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--fg-muted)" }}>Recommended Certifications</span>
                        </div>
                        <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                            {strategy.certifications?.map((c, i) => (
                                <div key={i} style={{ color: "var(--accent-emerald)", fontSize: "0.85rem" }}>• {c}</div>
                            ))}
                        </div>
                    </div>
                </div>
            </div>

            {/* Outreach DM Templates */}
            {outreachTemplates.length > 0 && (
                <div className="glass" style={{ padding: "28px", borderRadius: "var(--radius-xl)", border: "1px solid rgba(59,130,246,0.25)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "12px", marginBottom: "18px" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                            <div style={{ width: "36px", height: "36px", borderRadius: "var(--radius-lg)", background: "rgba(59,130,246,0.15)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                                <Send size={18} color="var(--brand)" />
                            </div>
                            <div>
                                <h3 className="font-display" style={{ color: "var(--fg-primary)", fontSize: "1.1rem", fontWeight: 700 }}>
                                    Targeted Cold Outreach DM Templates
                                </h3>
                                <p style={{ fontSize: "12px", color: "var(--fg-muted)" }}>Personalize placeholders before sending</p>
                            </div>
                        </div>

                        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                            {outreachTemplates.map((t, idx) => (
                                <button
                                    key={idx}
                                    type="button"
                                    aria-pressed={selectedTemplate === idx}
                                    onClick={() => setSelectedTemplate(idx)}
                                    style={{
                                        padding: "6px 14px",
                                        borderRadius: "8px",
                                        fontSize: "12px",
                                        fontWeight: 600,
                                        cursor: "pointer",
                                        border: selectedTemplate === idx ? "1px solid var(--brand)" : "1px solid var(--border-subtle)",
                                        background: selectedTemplate === idx ? "rgba(59,130,246,0.15)" : "var(--bg-surface)",
                                        color: selectedTemplate === idx ? "var(--brand-light)" : "var(--fg-muted)",
                                        transition: "all 0.2s ease"
                                    }}
                                >
                                    {t.target || `Template ${idx + 1}`}
                                </button>
                            ))}
                        </div>
                    </div>

                    {currentTemplate && (
                        <div style={{ padding: "18px", borderRadius: "12px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", display: "flex", flexDirection: "column", gap: "12px" }}>
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                                <div>
                                    <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--fg-muted)", textTransform: "uppercase" }}>Target Audience</span>
                                    <p style={{ fontSize: "13px", fontWeight: 600, color: "var(--brand-light)" }}>{currentTemplate.target}</p>
                                </div>
                                <button
                                    type="button"
                                    onClick={copyOutreach}
                                    className="btn btn-ghost btn-sm"
                                >
                                    {copiedTemplate ? <Check size={14} color="var(--accent-emerald)" /> : <Copy size={14} />}
                                    <span>{copiedTemplate ? "Copied" : "Copy Template"}</span>
                                </button>
                            </div>
                            <div>
                                <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--fg-muted)", textTransform: "uppercase" }}>Subject Line</span>
                                <p style={{ fontSize: "13px", color: "var(--fg-primary)", fontWeight: 500 }}>{currentTemplate.subject}</p>
                            </div>
                            <div style={{ padding: "14px", borderRadius: "8px", background: "var(--bg-base)", border: "1px solid var(--border-subtle)" }}>
                                <p style={{ fontSize: "13px", color: "var(--fg-secondary)", lineHeight: 1.65, whiteSpace: "pre-wrap" }}>{currentTemplate.message}</p>
                            </div>
                        </div>
                    )}
                </div>
            )}

            {/* Viral Project Showcase Post Draft */}
            {postDraftText && (
                <div className="glass" style={{ padding: "28px", borderRadius: "var(--radius-xl)", border: "1px solid rgba(139,92,246,0.25)" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", marginBottom: "16px", flexWrap: "wrap" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                            <div style={{ width: "36px", height: "36px", borderRadius: "var(--radius-lg)", background: "rgba(139,92,246,0.15)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                                <Sparkles size={18} color="var(--accent-purple)" />
                            </div>
                            <div>
                                <h3 className="font-display" style={{ color: "var(--fg-primary)", fontSize: "1.1rem", fontWeight: 700 }}>
                                    Viral Project Showcase Post Draft
                                </h3>
                                <p style={{ fontSize: "12px", color: "var(--fg-muted)" }}>Framework: Hook → Problem → Tech Stack & Architecture → Metrics → Call to Action</p>
                            </div>
                        </div>
                        <button
                            type="button"
                            onClick={copyPost}
                            className="btn btn-ghost btn-sm"
                        >
                            {copiedPost ? <Check size={14} color="var(--accent-emerald)" /> : <Copy size={14} />}
                            <span>{copiedPost ? "Copied" : "Copy Post Draft"}</span>
                        </button>
                    </div>

                    <div style={{ padding: "18px", borderRadius: "12px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)", display: "flex", flexDirection: "column", gap: "12px" }}>
                        {isStructuredDraft && typeof postDraft === "object" ? (
                            <>
                                {postDraft.hook && <p style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--fg-primary)" }}>{postDraft.hook}</p>}
                                {postDraft.problem && <p style={{ fontSize: "13px", color: "var(--fg-secondary)", lineHeight: 1.6 }}>{postDraft.problem}</p>}
                                {postDraft.stack_and_architecture && (
                                    <div style={{ padding: "10px 14px", background: "var(--bg-base)", borderRadius: "8px", border: "1px solid var(--border-subtle)", fontSize: "12.5px", color: "var(--brand-light)" }}>
                                        {postDraft.stack_and_architecture}
                                    </div>
                                )}
                                {postDraft.results_and_metrics && <p style={{ fontSize: "13px", color: "var(--accent-emerald)", fontWeight: 500 }}>📈 {postDraft.results_and_metrics}</p>}
                                {postDraft.call_to_action && <p style={{ fontSize: "13px", color: "var(--fg-muted)", fontStyle: "italic" }}>{postDraft.call_to_action}</p>}
                            </>
                        ) : (
                            <div className="markdown-content" style={{ fontSize: "13.5px", color: "var(--fg-secondary)", lineHeight: 1.7 }}>
                                <ReactMarkdown>{postDraftText}</ReactMarkdown>
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* About Section */}
            <div className="glass" style={{ padding: "28px", borderRadius: "var(--radius-xl)" }}>
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "12px", marginBottom: "18px", flexWrap: "wrap" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                        <div style={{ width: "36px", height: "36px", borderRadius: "var(--radius-lg)", background: "rgba(139,92,246,0.15)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                            <FileText size={18} color="var(--accent-purple)" />
                        </div>
                        <h3 className="font-display" style={{ color: "var(--fg-primary)", fontSize: "1.1rem", fontWeight: 700 }}>About Bio Section</h3>
                    </div>
                    <button
                        type="button"
                        onClick={copyBio}
                        className="btn btn-ghost btn-sm"
                    >
                        {copiedBio ? <Check size={14} color="var(--accent-emerald)" /> : <Copy size={14} />}
                        <span>{copiedBio ? "Copied" : "Copy Bio"}</span>
                    </button>
                </div>
                <div className="markdown-content" style={{ color: "var(--fg-secondary)", fontSize: "0.95rem", lineHeight: 1.75, background: "var(--bg-surface)", padding: "20px", borderRadius: "var(--radius-lg)", border: "1px solid var(--border-subtle)" }}>
                    <ReactMarkdown>{strategy.about_section || ""}</ReactMarkdown>
                </div>
            </div>

            {/* Profile Optimization & Search Visibility Signals */}
            {(strategy.profile_density_advice || searchTrends.length > 0) && (
                <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 300px), 1fr))", gap: "20px" }}>
                    {strategy.profile_density_advice && (
                        <div className="glass" style={{ padding: "24px", borderRadius: "var(--radius-xl)" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "12px" }}>
                                <Briefcase size={16} color="var(--brand-light)" />
                                <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--fg-primary)" }}>Profile Search Visibility Guide</span>
                            </div>
                            <p style={{ fontSize: "0.88rem", color: "var(--fg-secondary)", lineHeight: 1.65 }}>
                                {strategy.profile_density_advice}
                            </p>
                        </div>
                    )}

                    {searchTrends.length > 0 && (
                        <div className="glass" style={{ padding: "24px", borderRadius: "var(--radius-xl)" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "12px" }}>
                                <TrendingUp size={16} color="var(--accent-emerald)" />
                                <span style={{ fontSize: "0.85rem", fontWeight: 700, color: "var(--fg-primary)" }}>Recruiter Search Trends</span>
                            </div>
                            <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                                {searchTrends.map((trend, idx) => (
                                    <div key={idx} style={{ fontSize: "0.85rem", color: "var(--fg-secondary)", lineHeight: 1.5 }}>
                                        • {trend}
                                    </div>
                                ))}
                            </div>
                        </div>
                    )}
                </div>
            )}
        </div>
    );
}
