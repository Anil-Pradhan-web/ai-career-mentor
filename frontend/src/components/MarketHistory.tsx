import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { Activity, Trash2, X } from "lucide-react";
import type { MarketHistoryItem } from "@/types";

interface Props {
    history: MarketHistoryItem[];
    onSelect: (item: MarketHistoryItem) => void;
    onDelete: (id: string) => void;
    onClose: () => void;
}

export default function MarketHistory({ history, onSelect, onDelete, onClose }: Props) {
    const [mounted, setMounted] = useState(false);

    useEffect(() => {
        setMounted(true);
        const prevOverflow = document.body.style.overflow;
        document.body.style.overflow = "hidden";
        const onKeyDown = (e: KeyboardEvent) => {
            if (e.key === "Escape") onClose();
        };
        window.addEventListener("keydown", onKeyDown);
        return () => {
            document.body.style.overflow = prevOverflow;
            window.removeEventListener("keydown", onKeyDown);
        };
    }, [onClose]);

    if (!mounted) return null;

    const formatDate = (dateString?: string | null) => {
        if (!dateString) return "Recently";
        const parsed = new Date(dateString);
        if (Number.isNaN(parsed.getTime())) return "Recently";
        return new Intl.DateTimeFormat("en-IN", {
            day: "2-digit",
            month: "short",
            hour: "2-digit",
            minute: "2-digit",
        }).format(parsed);
    };

    return createPortal(
        <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="market-history-title"
            onClick={(e) => {
                if (e.target === e.currentTarget) onClose();
            }}
            style={{
                position: "fixed", top: 0, left: 0, width: "100%", height: "100vh",
                background: "rgba(2, 6, 23, 0.8)", backdropFilter: "blur(10px)",
                zIndex: 9999, display: "flex", alignItems: "center", justifyContent: "center", padding: "20px"
            }}
        >
            <div style={{
                width: "100%", maxWidth: "600px", background: "#0f172a", borderRadius: "24px",
                border: "1px solid rgba(255,255,255,0.1)", boxShadow: "0 25px 50px -12px rgba(0,0,0,0.5)",
                overflow: "hidden", display: "flex", flexDirection: "column", maxHeight: "80vh"
            }}>
                <div style={{ padding: "24px", borderBottom: "1px solid rgba(255,255,255,0.05)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                        <Activity size={20} color="#06b6d4" />
                        <h2 id="market-history-title" style={{ color: "white", fontSize: "1.2rem", fontWeight: 700 }}>Market Analysis History</h2>
                    </div>
                    <button
                        type="button"
                        aria-label="Close market history"
                        onClick={onClose}
                        className="btn btn-ghost btn-icon"
                        style={{ color: "rgba(255,255,255,0.65)" }}
                    >
                        <X size={24} />
                    </button>
                </div>

                <div style={{ flex: 1, overflowY: "auto", maxHeight: "calc(80vh - 90px)", padding: "16px" }}>
                    {history.length === 0 ? (
                        <div style={{ textAlign: "center", padding: "40px", color: "rgba(255,255,255,0.4)" }}>
                            No market analyses saved yet.
                        </div>
                    ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                            {history.map((item) => (
                                <div key={item.id} className="card-hover" style={{
                                    padding: "16px", borderRadius: "16px",
                                    display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px"
                                }}>
                                    <button
                                        type="button"
                                        onClick={() => onSelect(item)}
                                        style={{ cursor: "pointer", flex: 1, textAlign: "left", background: "transparent", border: "none", padding: 0, minWidth: 0 }}
                                    >
                                        <div style={{ color: "white", fontWeight: 600, marginBottom: "4px" }}>
                                            {item.target_role} • {item.location}
                                        </div>
                                        <div style={{ fontSize: "0.8rem", color: "rgba(255,255,255,0.5)" }}>
                                            {formatDate(item.created_at)}
                                        </div>
                                    </button>
                                    <button
                                        type="button"
                                        aria-label={`Delete ${item.target_role} in ${item.location} history item`}
                                        onClick={() => onDelete(item.id)}
                                        style={{ padding: "8px", borderRadius: "8px", background: "rgba(239,68,68,0.1)", border: "none", cursor: "pointer", flexShrink: 0 }}
                                    >
                                        <Trash2 size={16} color="#ef4444" />
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>,
        document.body
    );
}
