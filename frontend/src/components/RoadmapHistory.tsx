import React, { useState, useEffect } from "react";
import { createPortal } from "react-dom";
import { History, Trash2, X } from "lucide-react";

interface Props {
    history: any[];
    onSelect: (roadmap: any) => void;
    onDelete: (id: string) => Promise<void> | void;
    onClose: () => void;
}

function formatHistoryDate(dateString?: string): string {
    if (!dateString) return "Unknown date";
    const parsed = new Date(dateString);
    if (Number.isNaN(parsed.getTime())) return "Unknown date";
    return parsed.toLocaleDateString();
}

export default function RoadmapHistory({ history, onSelect, onDelete, onClose }: Props) {
    const [mounted, setMounted] = useState(false);
    const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
    const [deletingId, setDeletingId] = useState<string | null>(null);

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

    const handleConfirmDelete = async (id: string) => {
        setDeletingId(id);
        try {
            await onDelete(id);
            setConfirmDeleteId(null);
        } finally {
            setDeletingId(null);
        }
    };

    if (!mounted) return null;

    return createPortal(
        <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="roadmap-history-title"
            onClick={(e) => {
                if (e.target === e.currentTarget) onClose();
            }}
            style={{ position: "fixed", top: 0, left: 0, width: "100%", height: "100vh", background: "rgba(0,0,0,0.7)", backdropFilter: "blur(10px)", zIndex: 9999, display: "flex", alignItems: "center", justifyContent: "center", padding: "20px" }}
        >
            <div style={{ width: "100%", maxWidth: "600px", background: "var(--bg-card)", borderRadius: "var(--radius-xl)", border: "1px solid var(--border-default)", boxShadow: "0 25px 50px -12px rgba(0,0,0,0.5)", overflow: "hidden", display: "flex", flexDirection: "column", maxHeight: "80vh" }}>
                <div style={{ padding: "24px", borderBottom: "1px solid var(--border-subtle)", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
                        <History size={20} color="var(--accent-purple)" />
                        <h2 id="roadmap-history-title" className="font-display" style={{ color: "var(--fg-primary)", fontSize: "1.2rem", fontWeight: 700 }}>Roadmap History</h2>
                    </div>
                    <button
                        type="button"
                        aria-label="Close roadmap history"
                        onClick={onClose}
                        className="btn btn-ghost btn-icon"
                        style={{ color: "var(--fg-muted)" }}
                    >
                        <X size={24} />
                    </button>
                </div>
                <div style={{ flex: 1, overflowY: "auto", maxHeight: "calc(80vh - 90px)", padding: "16px" }}>
                    {history.length === 0 ? (
                        <div style={{ textAlign: "center", padding: "40px", color: "var(--fg-muted)" }}>No roadmaps generated yet.</div>
                    ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: "12px" }}>
                            {history.map((item) => {
                                const isConfirming = confirmDeleteId === item.id;
                                const isDeleting = deletingId === item.id;
                                return (
                                    <div key={item.id} className="card-hover" style={{ padding: "16px", borderRadius: "var(--radius-lg)", display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
                                        <button
                                            type="button"
                                            onClick={() => onSelect(item)}
                                            style={{ cursor: "pointer", flex: 1, textAlign: "left", background: "transparent", border: "none", padding: 0, minWidth: 0 }}
                                        >
                                            <div style={{ color: "var(--fg-primary)", fontWeight: 600, marginBottom: "4px" }}>{item.target_role}</div>
                                            <div style={{ fontSize: "0.8rem", color: "var(--fg-muted)" }}>Generated on {formatHistoryDate(item.created_at)}</div>
                                        </button>
                                        {isConfirming ? (
                                            <div style={{ display: "flex", alignItems: "center", gap: "6px", flexShrink: 0 }}>
                                                <button
                                                    type="button"
                                                    disabled={isDeleting}
                                                    onClick={() => setConfirmDeleteId(null)}
                                                    className="btn btn-secondary btn-sm"
                                                >
                                                    Cancel
                                                </button>
                                                <button
                                                    type="button"
                                                    disabled={isDeleting}
                                                    onClick={() => handleConfirmDelete(item.id)}
                                                    className="btn btn-sm"
                                                    style={{ background: "rgba(239,68,68,0.16)", color: "#fca5a5", borderColor: "rgba(239,68,68,0.35)" }}
                                                >
                                                    {isDeleting ? "Deleting..." : "Confirm"}
                                                </button>
                                            </div>
                                        ) : (
                                            <button
                                                type="button"
                                                aria-label={`Delete ${item.target_role} roadmap`}
                                                onClick={() => setConfirmDeleteId(item.id)}
                                                className="btn btn-ghost btn-icon"
                                                style={{ color: "var(--accent-rose)", flexShrink: 0 }}
                                            >
                                                <Trash2 size={16} />
                                            </button>
                                        )}
                                    </div>
                                );
                            })}
                        </div>
                    )}
                </div>
            </div>
        </div>,
        document.body
    );
}
