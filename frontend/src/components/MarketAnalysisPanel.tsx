import React from "react";
import { TrendingUp, DollarSign, Building2, Target, Activity, FileText, ExternalLink, Briefcase, Cpu, Search } from "lucide-react";
import { MarketTrends } from "@/types";

interface Props {
    data: MarketTrends;
    role: string;
}

const cleanQueryLoc = (location: string): string =>
    (location || "").replace(/[()/]/g, " ").replace(/\s+/g, " ").trim();

export const getMarketPortalLinks = (role: string, location: string, seniority?: string) => {
    const loc = cleanQueryLoc(location);
    const sen = seniority && seniority.toLowerCase() !== "mid" ? `${seniority} ` : "";
    const roleQuery = `${sen}${role}`.trim();
    const isIndia = /\b(india|bengaluru|bangalore|hyderabad|pune|mumbai|gurgaon|delhi|noida|chennai)\b/i.test(location || "");

    return [
        {
            label: "LinkedIn Jobs",
            href: `https://www.linkedin.com/jobs/search/?keywords=${encodeURIComponent(roleQuery)}&location=${encodeURIComponent(loc)}`,
            color: "#60a5fa",
            bg: "rgba(59,130,246,0.1)",
            border: "rgba(59,130,246,0.22)",
        },
        {
            label: isIndia ? "Naukri Search" : "Indeed Jobs",
            href: isIndia
                ? `https://www.google.com/search?q=${encodeURIComponent(`site:naukri.com ${roleQuery} jobs ${loc}`)}`
                : `https://www.indeed.com/jobs?q=${encodeURIComponent(roleQuery)}&l=${encodeURIComponent(loc)}`,
            color: "#34d399",
            bg: "rgba(16,185,129,0.1)",
            border: "rgba(16,185,129,0.22)",
        },
        {
            label: isIndia ? "AmbitionBox Salaries" : "Levels.fyi Salaries",
            href: isIndia
                ? `https://www.google.com/search?q=${encodeURIComponent(`site:ambitionbox.com ${roleQuery} salary ${loc}`)}`
                : `https://www.google.com/search?q=${encodeURIComponent(`site:levels.fyi ${roleQuery} salary ${loc}`)}`,
            color: "#fbbf24",
            bg: "rgba(251,191,36,0.1)",
            border: "rgba(251,191,36,0.22)",
        },
        {
            label: "Google Jobs",
            href: `https://www.google.com/search?q=${encodeURIComponent(`${roleQuery} jobs hiring in ${loc}`)}&ibp=htl;jobs`,
            color: "#c084fc",
            bg: "rgba(168,85,247,0.1)",
            border: "rgba(168,85,247,0.22)",
        },
    ];
};

export default function MarketAnalysisPanel({ data, role }: Props) {
    if (!data) return null;

    const skillsList = data.top_skills_freq || [];
    const companiesList = data.hiring_companies || data.company_hiring_stats || [];
    const hiringVol = data.hiring_volume || "Data unavailable";
    const salaryRange = typeof data.salary_range === "string" ? { formatted: data.salary_range } : (data.salary_range || {});
    const salaryLabel = salaryRange.formatted || "Data unavailable";
    const hasLiveData = data.is_live !== false;

    // Normalize negotiation_tactics (handles both dictionary and list of strings)
    const tactics: any = Array.isArray(data.negotiation_tactics)
        ? {
            base_salary_leverage: data.negotiation_tactics[0],
            equity_and_bonuses: data.negotiation_tactics[1],
            counter_offer_playbook: data.negotiation_tactics[2],
        }
        : data.negotiation_tactics;

    // Normalize emerging_signals (handles both array of objects and array of strings)
    const emergingSignals = Array.isArray(data.emerging_signals)
        ? data.emerging_signals.map((sig: any, idx: number) => {
            if (typeof sig === "string") {
                const parts = sig.split(":");
                return {
                    domain: parts.length > 1 ? parts[0].trim() : `Signal ${idx + 1}`,
                    growth_factor: undefined,
                    recommended_focus: parts.length > 1 ? parts.slice(1).join(":").trim() : sig,
                };
            }
            return sig;
        })
        : [];

    return (
        <div style={{ display: "flex", flexDirection: "column", gap: "28px" }} className="animate-fade-up">

            {/* ── Hero Header ─────────────────────────────────────────────── */}
            <div className="p-5 sm:p-8 lg:p-9" style={{
                position: "relative", overflow: "hidden",
                borderRadius: "28px",
                background: "linear-gradient(135deg, rgba(15,23,42,0.85) 0%, rgba(30,41,59,0.6) 100%)",
                backdropFilter: "blur(40px)", border: "1px solid rgba(255,255,255,0.08)",
                boxShadow: "0 30px 60px -12px rgba(0,0,0,0.5)"
            }}>
                {/* Glow accents */}
                <div style={{ position: "absolute", top: "-40%", right: "-5%", width: "350px", height: "350px", background: "radial-gradient(circle, rgba(6,182,212,0.12) 0%, transparent 70%)", borderRadius: "50%", pointerEvents: "none" }} />
                <div style={{ position: "absolute", bottom: "-40%", left: "-5%", width: "280px", height: "280px", background: "radial-gradient(circle, rgba(168,85,247,0.10) 0%, transparent 70%)", borderRadius: "50%", pointerEvents: "none" }} />

                {/* Top row: title + badge */}
                <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "12px", marginBottom: "28px", position: "relative", zIndex: 2 }}>
                    <div style={{ minWidth: 0 }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "8px" }}>
                            <Activity size={14} color="#06b6d4" />
                            <span style={{ fontSize: "0.75rem", fontWeight: 700, color: "#06b6d4", textTransform: "uppercase", letterSpacing: "0.08em" }}>Live Market Intelligence</span>
                        </div>
                        <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontSize: "clamp(1.25rem, 3vw, 1.7rem)", fontWeight: 900, margin: 0, letterSpacing: "-0.02em", color: "white", wordBreak: "break-word" }}>
                            {data.role || role}{" "}
                            <span style={{ color: "rgba(255,255,255,0.45)", fontWeight: 500, fontSize: "clamp(0.95rem, 2vw, 1.1rem)", marginLeft: "6px" }}>in {data.location}</span>
                        </h2>
                        {data.seniority && (
                            <span style={{ display: "inline-block", marginTop: "8px", padding: "4px 12px", borderRadius: "100px", background: "rgba(168,85,247,0.12)", border: "1px solid rgba(168,85,247,0.25)", color: "#c084fc", fontSize: "0.7rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em" }}>
                                {data.seniority} Level
                            </span>
                        )}
                    </div>
                    <div style={{
                        padding: "8px 20px", borderRadius: "100px", flexShrink: 0,
                        background: hasLiveData ? "rgba(16,185,129,0.1)" : "rgba(245,158,11,0.1)",
                        border: `1px solid ${hasLiveData ? "rgba(16,185,129,0.25)" : "rgba(245,158,11,0.25)"}`,
                        display: "flex", alignItems: "center", gap: "8px"
                    }}>
                        <div style={{ width: "7px", height: "7px", borderRadius: "50%", background: hasLiveData ? "#10b981" : "#f59e0b", boxShadow: `0 0 8px ${hasLiveData ? "#10b981" : "#f59e0b"}` }} />
                        <span style={{ color: hasLiveData ? "#10b981" : "#f59e0b", fontSize: "0.75rem", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.05em" }}>
                            {hasLiveData ? "Live Verified" : "Fallback Data"}
                        </span>
                    </div>
                </div>

                {/* Stat cards row */}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 relative z-[2]">
                    {/* Salary */}
                    <div style={{ padding: "24px", borderRadius: "20px", background: "rgba(255,255,255,0.03)", border: "1px solid rgba(255,255,255,0.06)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
                            <div style={{ padding: "6px", borderRadius: "8px", background: "rgba(16,185,129,0.1)" }}><DollarSign size={15} color="#10b981" /></div>
                            <span style={{ fontSize: "0.7rem", fontWeight: 700, color: "rgba(255,255,255,0.45)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Average Salary</span>
                        </div>
                        <div style={{ fontSize: "1.15rem", fontWeight: 800, color: "white", lineHeight: 1.3 }}>{salaryLabel}</div>
                    </div>

                    {/* Demand */}
                    <div style={{ padding: "24px", borderRadius: "20px", background: "rgba(255,255,255,0.03)", border: "1px solid rgba(255,255,255,0.06)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
                            <div style={{ padding: "6px", borderRadius: "8px", background: "rgba(6,182,212,0.1)" }}><TrendingUp size={15} color="#06b6d4" /></div>
                            <span style={{ fontSize: "0.7rem", fontWeight: 700, color: "rgba(255,255,255,0.45)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Demand Trend</span>
                        </div>
                        <div style={{ fontSize: "1.15rem", fontWeight: 800, color: "white" }}>{data.market_trend || "Stable Demand"}</div>
                    </div>

                    {/* Openings */}
                    <div style={{ padding: "24px", borderRadius: "20px", background: "rgba(255,255,255,0.03)", border: "1px solid rgba(255,255,255,0.06)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "12px" }}>
                            <div style={{ padding: "6px", borderRadius: "8px", background: "rgba(244,63,94,0.1)" }}><Briefcase size={15} color="#f43f5e" /></div>
                            <span style={{ fontSize: "0.7rem", fontWeight: 700, color: "rgba(255,255,255,0.45)", textTransform: "uppercase", letterSpacing: "0.06em" }}>Live Openings</span>
                        </div>
                        <div style={{ fontSize: "1.15rem", fontWeight: 800, color: "white" }}>{hiringVol}</div>
                    </div>
                </div>

                {/* 1-Click Direct Portal Query Links */}
                <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: "8px", marginTop: "20px", position: "relative", zIndex: 2 }}>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: "5px", fontSize: "0.7rem", fontWeight: 700, color: "rgba(255,255,255,0.45)", textTransform: "uppercase", letterSpacing: "0.06em", marginRight: "4px" }}>
                        <Search size={12} color="#38bdf8" />
                        Explore Live:
                    </span>
                    {getMarketPortalLinks(data.role || role, data.location || "", data.seniority).map((portal) => (
                        <a
                            key={portal.label}
                            href={portal.href}
                            target="_blank"
                            rel="noreferrer"
                            style={{
                                display: "inline-flex",
                                alignItems: "center",
                                gap: "6px",
                                padding: "6px 12px",
                                borderRadius: "100px",
                                background: portal.bg,
                                border: `1px solid ${portal.border}`,
                                color: portal.color,
                                fontSize: "0.75rem",
                                fontWeight: 700,
                                textDecoration: "none",
                            }}
                        >
                            <span>{portal.label}</span>
                            <ExternalLink size={11} />
                        </a>
                    ))}
                </div>
            </div>

            {/* ── Executive Summary ───────────────────────────────────────── */}
            {data.summary && (
                <div className="p-5 sm:p-7" style={{
                    borderRadius: "20px",
                    background: "linear-gradient(90deg, rgba(168,85,247,0.06) 0%, rgba(6,182,212,0.03) 100%)",
                    border: "1px solid rgba(168,85,247,0.15)", borderLeft: "4px solid #a855f7"
                }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "14px" }}>
                        <FileText size={18} color="#a855f7" />
                        <h3 style={{ color: "white", fontSize: "1rem", fontWeight: 800, margin: 0 }}>Executive Market Summary</h3>
                    </div>
                    <p style={{ color: "rgba(255,255,255,0.78)", fontSize: "0.95rem", lineHeight: "1.75", margin: 0 }}>
                        {data.summary}
                    </p>
                </div>
            )}

            {/* ── Skill Matrix ────────────────────────────────────────────── */}
            {skillsList.length > 0 && (
                <div className="p-5 sm:p-8" style={{ borderRadius: "24px", background: "rgba(15,23,42,0.5)", border: "1px solid rgba(255,255,255,0.06)" }}>
                    <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "10px", marginBottom: "24px" }}>
                        <div style={{ padding: "8px", borderRadius: "10px", background: "rgba(251,191,36,0.1)" }}><Target size={18} color="#fbbf24" /></div>
                        <h3 style={{ color: "white", fontSize: "1.05rem", fontWeight: 800, margin: 0 }}>Core Skill Matrix</h3>
                        <span style={{ marginLeft: "auto", fontSize: "0.7rem", color: "rgba(255,255,255,0.45)", fontWeight: 600 }}>{skillsList.length} skills · source coverage</span>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: "14px" }}>
                        {skillsList.map((item: any, i: number) => {
                            const rawFreq = Number(item.frequency);
                            const freq = Math.max(5, Math.min(100, Number.isFinite(rawFreq) ? rawFreq : 50));
                            const isHigh = freq >= 70;
                            const isMed = freq >= 35 && freq < 70;
                            const barColor = isHigh ? "#fbbf24" : isMed ? "#06b6d4" : "#818cf8";
                            const labelColor = isHigh ? "#fcd34d" : isMed ? "#67e8f9" : "#c7d2fe";
                            const skillName = typeof item === "string" ? item : item?.skill || `Skill ${i + 1}`;
                            return (
                                <div key={i} className="flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-4">
                                    <span
                                        className="w-full sm:w-40 shrink-0 sm:text-right text-sm font-bold truncate"
                                        style={{ color: labelColor }}
                                        title={skillName}
                                    >
                                        {skillName}
                                    </span>
                                    <div className="flex items-center gap-3 flex-1 min-w-0">
                                        <div
                                            role="progressbar"
                                            aria-label={`${skillName} frequency`}
                                            aria-valuenow={freq}
                                            aria-valuemin={0}
                                            aria-valuemax={100}
                                            style={{ flex: 1, height: "10px", borderRadius: "100px", background: "rgba(255,255,255,0.06)", overflow: "hidden" }}
                                        >
                                            <div style={{
                                                height: "100%", width: `${freq}%`, borderRadius: "100px",
                                                background: `linear-gradient(90deg, ${barColor}, ${barColor}99)`,
                                                transition: "width 0.8s cubic-bezier(0.16, 1, 0.3, 1)",
                                                boxShadow: isHigh ? `0 0 12px ${barColor}44` : `0 0 8px ${barColor}22`
                                            }} />
                                        </div>
                                        <span style={{ width: "40px", flexShrink: 0, color: "rgba(255,255,255,0.65)", fontSize: "0.8rem", fontWeight: 800, textAlign: "right" }}>
                                            {freq}%
                                        </span>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}

            {/* ── Compensation Negotiation Playbook ───────────────────────── */}
            {tactics && (tactics.base_salary_leverage || tactics.equity_and_bonuses || tactics.counter_offer_playbook) && (
                <div className="p-5 sm:p-8" style={{
                    borderRadius: "24px",
                    background: "rgba(15,23,42,0.6)", border: "1px solid rgba(16,185,129,0.25)"
                }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "20px" }}>
                        <div style={{ padding: "8px", borderRadius: "10px", background: "rgba(16,185,129,0.15)" }}>
                            <DollarSign size={18} color="var(--accent-emerald)" />
                        </div>
                        <div>
                            <h3 style={{ color: "white", fontSize: "1.05rem", fontWeight: 800, margin: 0 }}>
                                Compensation Negotiation Playbook
                            </h3>
                            <p style={{ fontSize: "12px", color: "var(--fg-muted)", margin: 0 }}>Strategic leverage guidelines for base, equity, and competing offers</p>
                        </div>
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 280px), 1fr))", gap: "16px" }}>
                        {tactics.base_salary_leverage && (
                            <div style={{ padding: "16px", borderRadius: "14px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
                                <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--accent-emerald)", textTransform: "uppercase" }}>Base Salary Leverage</span>
                                <p style={{ fontSize: "13px", color: "var(--fg-secondary)", marginTop: "6px", lineHeight: 1.5 }}>
                                    {tactics.base_salary_leverage}
                                </p>
                            </div>
                        )}
                        {tactics.equity_and_bonuses && (
                            <div style={{ padding: "16px", borderRadius: "14px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
                                <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--brand-light)", textTransform: "uppercase" }}>Equity & Bonus Strategy</span>
                                <p style={{ fontSize: "13px", color: "var(--fg-secondary)", marginTop: "6px", lineHeight: 1.5 }}>
                                    {tactics.equity_and_bonuses}
                                </p>
                            </div>
                        )}
                        {tactics.counter_offer_playbook && (
                            <div style={{ padding: "16px", borderRadius: "14px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
                                <span style={{ fontSize: "11px", fontWeight: 700, color: "var(--accent-amber)", textTransform: "uppercase" }}>Counter-Offer Execution</span>
                                <p style={{ fontSize: "13px", color: "var(--fg-secondary)", marginTop: "6px", lineHeight: 1.5 }}>
                                    {tactics.counter_offer_playbook}
                                </p>
                            </div>
                        )}
                    </div>
                </div>
            )}

            {/* ── Emerging Sub-Skills ─────────────────────────────────── */}
            {emergingSignals.length > 0 && (
                <div className="p-5 sm:p-8" style={{
                    borderRadius: "24px",
                    background: "rgba(15,23,42,0.6)", border: "1px solid rgba(59,130,246,0.25)"
                }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "20px" }}>
                        <div style={{ padding: "8px", borderRadius: "10px", background: "rgba(59,130,246,0.15)" }}>
                            <TrendingUp size={18} color="var(--brand)" />
                        </div>
                        <div>
                            <h3 style={{ color: "white", fontSize: "1.05rem", fontWeight: 800, margin: 0 }}>
                                Emerging Sub-Skill Signals
                            </h3>
                            <p style={{ fontSize: "12px", color: "var(--fg-muted)", margin: 0 }}>Specialized capabilities observed in current listings</p>
                        </div>
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))", gap: "14px" }}>
                        {emergingSignals.map((signal: any, idx: number) => (
                            <div key={idx} style={{ padding: "16px", borderRadius: "14px", background: "var(--bg-surface)", border: "1px solid var(--border-subtle)" }}>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "6px", gap: "8px" }}>
                                    <span style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--fg-primary)" }}>{signal.domain}</span>
                                    {signal.growth_factor && (
                                        <span style={{ fontSize: "10px", fontWeight: 800, padding: "2px 8px", borderRadius: "100px", background: "rgba(16,185,129,0.1)", color: "var(--accent-emerald)", border: "1px solid rgba(16,185,129,0.2)" }}>
                                            {signal.growth_factor}
                                        </span>
                                    )}
                                </div>
                                {signal.recommended_focus && (
                                    <p style={{ fontSize: "12px", color: "var(--fg-secondary)", lineHeight: 1.5, display: "flex", alignItems: "flex-start", gap: "6px" }}>
                                        <Target size={13} style={{ color: "var(--brand-light)", flexShrink: 0, marginTop: "3px" }} />
                                        <span>{signal.recommended_focus}</span>
                                    </p>
                                )}
                            </div>
                        ))}
                    </div>
                </div>
            )}

            {/* ── Top Hiring Companies (Full Width) ───────────────────────── */}
            {companiesList.length > 0 && (
                <div className="p-5 sm:p-8" style={{ borderRadius: "24px", background: "rgba(15,23,42,0.5)", border: "1px solid rgba(255,255,255,0.06)" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "24px" }}>
                        <div style={{ padding: "8px", borderRadius: "10px", background: "rgba(244,63,94,0.1)" }}><Building2 size={18} color="#f43f5e" /></div>
                        <h3 style={{ color: "white", fontSize: "1.05rem", fontWeight: 800, margin: 0 }}>Top Hiring Companies</h3>
                        <span style={{ marginLeft: "auto", fontSize: "0.7rem", color: "rgba(255,255,255,0.45)", fontWeight: 600 }}>{companiesList.length} found</span>
                    </div>
                    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 320px), 1fr))", gap: "12px" }}>
                        {companiesList.map((company: any, i: number) => {
                            const companyName = typeof company === "string" ? company : company?.name || "Hiring Partner";
                            const rawVolume = typeof company === "object" && company?.hiring_volume ? String(company.hiring_volume) : "";
                            return (
                                <div key={i} style={{
                                    display: "flex", alignItems: "center", gap: "10px",
                                    padding: "14px 16px", borderRadius: "14px",
                                    background: "rgba(255,255,255,0.025)", border: "1px solid rgba(255,255,255,0.06)"
                                }}>
                                    <div style={{ width: "8px", height: "8px", borderRadius: "50%", background: "#f43f5e", boxShadow: "0 0 8px rgba(244,63,94,0.4)", flexShrink: 0 }} />
                                    <div style={{ minWidth: 0 }}>
                                        <div style={{ color: "rgba(255,255,255,0.92)", fontWeight: 700, fontSize: "0.95rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                                            {companyName}
                                        </div>
                                        <div style={{ color: "rgba(255,255,255,0.45)", fontSize: "0.7rem", fontWeight: 600 }}>
                                            {rawVolume && rawVolume.toUpperCase() !== "UNKNOWN" ? rawVolume : "Active openings"}
                                        </div>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </div>
            )}

            {/* ── Provider metadata ───────────────────────────────────────── */}
            {data.provider && (
                <div style={{ display: "flex", alignItems: "center", gap: "8px", padding: "12px 20px", borderRadius: "12px", background: "rgba(255,255,255,0.02)", border: "1px solid rgba(255,255,255,0.04)", alignSelf: "flex-start" }}>
                    <Cpu size={13} color="rgba(255,255,255,0.3)" />
                    <span style={{ fontSize: "0.7rem", color: "rgba(255,255,255,0.3)", fontWeight: 600 }}>
                        Powered by {data.provider.toUpperCase()} · {hasLiveData ? "Live Data" : "Fallback"}
                    </span>
                </div>
            )}
        </div>
    );
}
