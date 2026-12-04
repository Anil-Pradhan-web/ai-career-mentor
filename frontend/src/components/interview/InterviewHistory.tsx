import React, { useEffect } from "react";
import { History, Trash2, X, Star, Clock } from "lucide-react";

interface Props {
    history: any[];
    onSelect: (session: any) => void;
    onDelete: (id: string) => void;
    onClose: () => void;
}

function formatSessionTimestamp(dateString?: string): string {
    if (!dateString) return "Recently";
    const parsed = new Date(dateString);
    if (Number.isNaN(parsed.getTime())) return "Recently";
    return parsed.toLocaleString([], {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
    });
}

export default function InterviewHistory({ history, onSelect, onDelete, onClose }: Props) {
    useEffect(() => {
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

    return (
        <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="interview-history-title"
            onClick={(e) => {
                if (e.target === e.currentTarget) onClose();
            }}
            style={{
                position: "fixed", top: 0, left: 0, width: "100%", height: "100%",
                background: "rgba(0, 0, 0, 0.7)", backdropFilter: "blur(12px)",
                zIndex: 200, display: "flex", alignItems: "center", justifyContent: "center", padding: "20px"
            }}
        >
            <div className="card animate-scale-in" style={{
                width: "100%", maxWidth: "540px",
                display: "flex", flexDirection: "column", maxHeight: "80vh", overflow: "hidden"
            }}>
                <div style={{
                    padding: "20px 24px", borderBottom: "1px solid var(--border-subtle)",
                    display: "flex", justifyContent: "space-between", alignItems: "center"
                }}>
                    <div className="flex items-center gap-2">
                        <History size={16} style={{ color: "var(--brand)" }} />
                        <h3 id="interview-history-title" style={{ color: "var(--fg-primary)", fontSize: "1rem", fontWeight: 700 }}>Session History</h3>
                    </div>
                    <button
                        type="button"
                        aria-label="Close session history"
                        onClick={onClose}
                        className="btn btn-ghost btn-icon"
                        style={{ color: "var(--fg-muted)" }}
                    >
                        <X size={18} />
                    </button>
                </div>

                <div style={{ flex: 1, overflowY: "auto", padding: "12px" }}>
                    {history.length === 0 ? (
                        <div style={{ textAlign: "center", padding: "48px 20px", color: "var(--fg-muted)" }}>
                            <History size={28} style={{ margin: "0 auto 12px", opacity: 0.4 }} />
                            <p style={{ fontSize: "0.8125rem" }}>No interview sessions yet</p>
                        </div>
                    ) : (
                        <div className="flex flex-col" style={{ gap: "8px" }}>
                            {history.map((item) => (
                                <div
                                    key={item.id}
                                    className="card-hover"
                                    style={{
                                        padding: "14px 16px", borderRadius: "var(--radius-lg)",
                                        display: "flex", justifyContent: "space-between", alignItems: "center", gap: "10px"
                                    }}
                                >
                                    <button
                                        type="button"
                                        onClick={() => onSelect(item)}
                                        style={{
                                            flex: 1, minWidth: 0, textAlign: "left",
                                            background: "transparent", border: "none", padding: 0, cursor: "pointer"
                                        }}
                                    >
                                        <div style={{
                                            color: "var(--fg-primary)", fontWeight: 600, fontSize: "0.875rem",
                                            marginBottom: "4px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap"
                                        }}>
                                            {item.target_role}
                                            {item.company_name ? ` @ ${item.company_name}` : ""}
                                        </div>
                                        <div className="flex items-center flex-wrap" style={{ gap: "10px", fontSize: "0.75rem", color: "var(--fg-muted)" }}>
                                            <span className="flex items-center gap-1">
                                                <Clock size={11} />
                                                {formatSessionTimestamp(item.created_at)}
                                            </span>
                                            {item.score != null && (
                                                <span className="flex items-center gap-1" style={{ color: "var(--accent-emerald)" }}>
                                                    <Star size={11} />
                                                    {Math.round(item.score)}%
                                                </span>
                                            )}
                                            {item.status && (
                                                <span className="capitalize text-[11px] px-2 py-0.5 rounded bg-white/[0.05] text-slate-300">
                                                    {String(item.status).replace("_", " ")}
                                                </span>
                                            )}
                                        </div>
                                    </button>
                                    <button
                                        type="button"
                                        aria-label={`Delete ${item.target_role} interview session`}
                                        onClick={() => onDelete(item.id)}
                                        className="btn btn-ghost btn-icon"
                                        style={{ color: "var(--accent-rose)", flexShrink: 0 }}
                                    >
                                        <Trash2 size={14} />
                                    </button>
                                </div>
                            ))}
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
