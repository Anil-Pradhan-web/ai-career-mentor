"use client";

import React, { useState, useEffect, useRef } from "react";
import { Target, Building2, Sparkles, Loader2, Play, Search, ChevronDown, ChevronUp } from "lucide-react";
import { getMarketConfig } from "@/services/api";

interface Props {
    onStart: (role: string, company: any) => void;
    loading: boolean;
}

export default function InterviewWizard({ onStart, loading }: Props) {
    const [config, setConfig] = useState<any>(null);
    const [role, setRole] = useState("");
    const [company, setCompany] = useState<any>(null);
    const [isOpen, setIsOpen] = useState(false);
    const [searchQuery, setSearchQuery] = useState("");
    const dropdownRef = useRef<HTMLDivElement>(null);

    useEffect(() => {
        getMarketConfig().then(data => {
            setConfig(data);
            if (data.roles?.length) setRole(data.roles[0]);
            if (data.companies?.length) setCompany(data.companies[0]);
        }).catch(console.error);
    }, []);

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setIsOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => {
            document.removeEventListener("mousedown", handleClickOutside);
        };
    }, []);

    if (!config) {
        return (
            <div className="flex items-center justify-center" style={{ padding: "80px" }}>
                <Loader2 className="animate-spin" size={28} style={{ color: "var(--brand)" }} />
            </div>
        );
    }

    const filteredCompanies = searchQuery.trim() === ""
        ? config.companies
        : config.companies.filter((c: any) => {
            const q = searchQuery.toLowerCase();
            return c.name.toLowerCase().includes(q) || (c.domain && c.domain.toLowerCase().includes(q));
        });

    const groupedFilteredCompanies = filteredCompanies.reduce((acc: any, c: any) => {
        const tier = c.tier || "other";
        if (!acc[tier]) acc[tier] = [];
        acc[tier].push(c);
        return acc;
    }, {});

    const getTierLabel = (tier: string) => {
        const labels: Record<string, string> = {
            "FAANG": "FAANG & Big Tech",
            "ai": "AI & Frontier Tech",
            "analytics-data": "Data & Analytics Platforms",
            "fintech": "Fintech & Banking",
            "hft": "Quantitative & HFT",
            "top-indian-product": "Indian Product Unicorns",
            "saas-cloud": "Cloud, DevOps & SaaS",
            "mid-product": "High-Growth Products",
            "security": "Cybersecurity & Infra",
            "gaming": "Gaming & Metaverses",
            "hardware": "Hardware & Systems",
            "indian-service": "IT Consulting & Services",
            "other": "Specialized & Tech",
        };
        return labels[tier] || tier.toUpperCase();
    };

    return (
        <div className="animate-fade-up" style={{ maxWidth: "640px", margin: "0 auto" }}>
            <div className="card" style={{ padding: "36px 32px", border: "1px solid var(--border-default)", borderRadius: "var(--radius-xl)" }}>
                {/* Header */}
                <div className="text-center" style={{ marginBottom: "28px" }}>
                    <div className="flex items-center justify-center gap-2" style={{ marginBottom: "10px" }}>
                        <div style={{
                            width: "38px", height: "38px", borderRadius: "12px",
                            background: "var(--brand-glow)", display: "flex", alignItems: "center", justifyContent: "center"
                        }}>
                            <Sparkles size={20} style={{ color: "var(--brand)" }} />
                        </div>
                    </div>
                    <h2 className="font-display" style={{ fontSize: "1.55rem", fontWeight: 800, color: "var(--fg-primary)", marginBottom: "6px", letterSpacing: "-0.02em" }}>
                        Launch Mock Interview
                    </h2>
                    <p style={{ fontSize: "0.85rem", color: "var(--fg-muted)" }}>
                        6 friendly fresher-level questions with interactive voice audio & code editor
                    </p>
                </div>

                <div className="flex flex-col" style={{ gap: "20px" }}>
                    {/* Role */}
                    <div>
                        <label className="text-label" style={{ display: "flex", alignItems: "center", gap: "6px", marginBottom: "8px" }}>
                            <Target size={13} style={{ color: "var(--brand)" }} /> Target Role
                        </label>
                        <select
                            value={role}
                            onChange={(e) => setRole(e.target.value)}
                            className="input"
                            style={{ padding: "11px 14px", fontSize: "0.875rem", cursor: "pointer" }}
                        >
                            {config.roles.map((r: string) => <option key={r} value={r}>{r}</option>)}
                        </select>
                    </div>

                    {/* Company Dropdown */}
                    <div style={{ position: "relative" }} ref={dropdownRef}>
                        <label className="text-label" style={{ display: "flex", alignItems: "center", gap: "6px", marginBottom: "8px" }}>
                            <Building2 size={13} style={{ color: "var(--accent-cyan)" }} /> Target Company
                        </label>
                        <div
                            onClick={() => setIsOpen(!isOpen)}
                            className="input"
                            style={{
                                padding: "11px 14px", cursor: "pointer", display: "flex",
                                justifyContent: "space-between", alignItems: "center"
                            }}
                        >
                            <div style={{ display: "flex", alignItems: "center", gap: "8px", minWidth: 0 }}>
                                <span style={{ fontSize: "0.875rem", color: company ? "var(--fg-primary)" : "var(--fg-muted)", fontWeight: 600 }}>
                                    {company ? company.name : "Select Company"}
                                </span>
                                {company?.domain && (
                                    <span style={{ fontSize: "0.72rem", color: "var(--fg-muted)", background: "rgba(255,255,255,0.06)", padding: "2px 8px", borderRadius: "999px", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                                        {company.domain}
                                    </span>
                                )}
                            </div>
                            {isOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                        </div>

                        {isOpen && (
                            <div
                                data-lenis-prevent
                                onWheel={(e) => e.stopPropagation()}
                                style={{
                                    position: "absolute", top: "100%", left: 0, right: 0, marginTop: "6px",
                                    background: "var(--bg-elevated)", border: "1px solid var(--border-default)",
                                    borderRadius: "var(--radius-lg)", boxShadow: "0 16px 36px rgba(0,0,0,0.5)",
                                    maxHeight: "300px", overflowY: "auto", overscrollBehavior: "contain",
                                    zIndex: 50, padding: "8px"
                                }}
                            >
                                <div style={{ position: "sticky", top: 0, background: "var(--bg-elevated)", paddingBottom: "8px", zIndex: 10 }}>
                                    <div style={{ position: "relative" }}>
                                        <Search size={14} style={{ position: "absolute", left: "10px", top: "10px", color: "var(--fg-muted)" }} />
                                        <input
                                            type="text"
                                            value={searchQuery}
                                            onChange={(e) => setSearchQuery(e.target.value)}
                                            placeholder="Search companies..."
                                            className="input"
                                            style={{ paddingLeft: "30px", fontSize: "0.8rem", height: "34px" }}
                                            autoFocus
                                        />
                                    </div>
                                </div>
                                {Object.keys(groupedFilteredCompanies).length === 0 ? (
                                    <div style={{ padding: "16px", textAlign: "center", color: "var(--fg-muted)", fontSize: "0.8rem" }}>No companies found</div>
                                ) : (
                                    Object.entries(groupedFilteredCompanies).map(([tier, comps]: [string, any]) => (
                                        <div key={tier} style={{ marginBottom: "8px" }}>
                                            <div style={{ fontSize: "0.7rem", fontWeight: 700, color: "var(--fg-muted)", padding: "4px 8px", textTransform: "uppercase" }}>
                                                {getTierLabel(tier)}
                                            </div>
                                            {comps.map((c: any) => (
                                                <div
                                                    key={c.name}
                                                    onClick={() => {
                                                        setCompany(c);
                                                        setIsOpen(false);
                                                        setSearchQuery("");
                                                    }}
                                                    style={{
                                                        padding: "8px 12px", borderRadius: "6px", cursor: "pointer",
                                                        display: "flex", alignItems: "center", justifyContent: "space-between", gap: "8px",
                                                        fontSize: "0.85rem", color: company?.name === c.name ? "var(--brand)" : "var(--fg-primary)",
                                                        background: company?.name === c.name ? "var(--brand-glow)" : "transparent",
                                                        fontWeight: company?.name === c.name ? 700 : 500
                                                    }}
                                                    className="hover:bg-slate-800"
                                                >
                                                    <span>{c.name}</span>
                                                    {c.domain && (
                                                        <span style={{
                                                            fontSize: "0.72rem",
                                                            color: "var(--fg-muted)",
                                                            fontWeight: 400,
                                                            whiteSpace: "nowrap",
                                                            overflow: "hidden",
                                                            textOverflow: "ellipsis",
                                                            maxWidth: "48%"
                                                        }}>
                                                            {c.domain}
                                                        </span>
                                                    )}
                                                </div>
                                            ))}
                                        </div>
                                    ))
                                )}
                            </div>
                        )}
                    </div>

                    <div className="rounded-xl bg-slate-900/60 border border-white/[0.06] px-4 py-3 text-xs text-slate-300 leading-relaxed">
                        6 structured fresher questions: Introduction, Core CS, LeetCode coding (Python / Java / C++ recommended), Resume project, Role design &amp; {company?.name || "company"} domain.
                    </div>

                    {/* Start Action Button */}
                    <button
                        type="button"
                        onClick={() => onStart(role, company)}
                        disabled={loading || !role || !company}
                        className="btn btn-primary"
                        style={{
                            width: "100%", padding: "14px", marginTop: "8px",
                            display: "flex", alignItems: "center", justifyContent: "center", gap: "8px",
                            fontSize: "0.95rem", fontWeight: 700
                        }}
                    >
                        {loading ? <Loader2 className="animate-spin" size={18} /> : <Play size={18} fill="currentColor" />}
                        <span>Start Interview Simulation</span>
                    </button>
                </div>
            </div>
        </div>
    );
}
