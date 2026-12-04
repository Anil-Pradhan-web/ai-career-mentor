import React from "react";
import ReactMarkdown from "react-markdown";
import { Bot, User, Code2 } from "lucide-react";

interface ProblemCardData {
    title?: string;
    statement?: string;
    example?: string;
    constraints?: string[];
    starter_code?: string;
    starter_language?: string;
}

interface Props {
    msg: {
        role: string;
        content: string;
        type?: string;
        is_follow_up?: boolean;
        is_clarification?: boolean;
        requires_code?: boolean;
        problem_card?: ProblemCardData | null;
        question_number?: number;
        total_questions?: number;
    };
    codingMode: boolean;
    isSpeaking?: boolean;
    onOpenCodeEditor?: () => void;
}

function MarkdownBubble({ content, isCandidate = false }: { content: string; isCandidate?: boolean }) {
    if (!content) return null;
    return (
        <div className={`markdown-content break-words ${isCandidate ? "text-sm leading-relaxed text-white" : "text-[15px] leading-[1.7] text-slate-100"}`}>
            <ReactMarkdown
                components={{
                    pre: ({ children }) => (
                        <pre
                            style={{
                                background: isCandidate ? "rgba(15, 23, 42, 0.92)" : "var(--bg-base)",
                                padding: "14px 18px",
                                borderRadius: "var(--radius-lg)",
                                overflowX: "auto",
                                overflowY: "auto",
                                maxHeight: "300px",
                                margin: "12px 0",
                                whiteSpace: "pre",
                                fontFamily: "var(--font-mono), ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
                                fontSize: "0.8125rem",
                                border: isCandidate ? "1px solid rgba(255, 255, 255, 0.15)" : "1px solid var(--border-default)",
                                color: isCandidate ? "#f1f5f9" : "var(--fg-secondary)",
                            }}
                        >
                            {children}
                        </pre>
                    ),
                    code: ({ className, children, ...props }) => {
                        const isBlock = Boolean(className) || String(children).includes("\n");
                        if (isBlock) {
                            return (
                                <code className={className} {...props}>
                                    {children}
                                </code>
                            );
                        }
                        return (
                            <code
                                style={{
                                    padding: "1px 5px",
                                    borderRadius: "4px",
                                    background: isCandidate ? "rgba(15, 23, 42, 0.45)" : "rgba(255, 255, 255, 0.08)",
                                    fontFamily: "var(--font-mono), ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
                                    fontSize: "0.85em",
                                }}
                                {...props}
                            >
                                {children}
                            </code>
                        );
                    },
                    a: ({ href, children }) => (
                        <a href={href} target="_blank" rel="noreferrer" className="underline text-blue-300 hover:text-blue-200">
                            {children}
                        </a>
                    ),
                }}
            >
                {content}
            </ReactMarkdown>
        </div>
    );
}

export const ChatMessage = React.memo(({ msg, codingMode, isSpeaking, onOpenCodeEditor }: Props) => {
    if (msg.role === "system" || msg.type === "session_meta" || !msg.content?.trim()) return null;

    const isInterviewer = msg.role === "interviewer" || msg.role === "interviewer_stream";
    const isCandidate = msg.role === "candidate";

    const roundLabel = isInterviewer
        ? msg.type === "concluding"
            ? "Closing"
            : msg.is_clarification
                ? "Clarification"
                : msg.is_follow_up
                    ? "Follow-up"
                    : msg.question_number
                        ? `Question ${msg.question_number}${msg.total_questions ? ` of ${msg.total_questions}` : ""}`
                        : null
        : null;

    const problemCard = msg.problem_card;
    const hasProblemCard = Boolean(isInterviewer && problemCard && (problemCard.title || problemCard.statement));

    return (
        <div
            className="animate-fade-in flex gap-3.5 mb-5"
            style={{
                maxWidth: isCandidate ? "82%" : "96%",
                alignSelf: isCandidate ? "flex-end" : "flex-start",
                marginLeft: isCandidate ? "auto" : undefined,
                flexDirection: isCandidate ? "row-reverse" : "row",
            }}
        >
            <div className="shrink-0 mt-0.5">
                {isInterviewer ? (
                    <div
                        className={`w-9 h-9 rounded-xl flex items-center justify-center text-white bg-gradient-to-br from-blue-600 to-indigo-600 ${
                            isSpeaking ? "ring-2 ring-blue-400/60 shadow-lg shadow-blue-500/30" : ""
                        }`}
                    >
                        <Bot size={17} />
                    </div>
                ) : (
                    <div className="w-8 h-8 rounded-lg bg-slate-800 border border-white/10 flex items-center justify-center text-slate-300">
                        <User size={15} />
                    </div>
                )}
            </div>

            <div
                className={`flex-1 min-w-0 rounded-2xl ${
                    isCandidate
                        ? "px-4 py-3 bg-blue-600/90 text-white rounded-br-sm shadow-md shadow-blue-950/30"
                        : "px-5 py-4 bg-[#131D31] border border-white/[0.09] text-slate-100 rounded-bl-sm shadow-lg shadow-black/20"
                }`}
            >
                <div className="flex items-center justify-between gap-2 mb-2">
                    <span className={`text-xs font-semibold ${isCandidate ? "text-blue-100/90" : "text-blue-300"}`}>
                        {isCandidate ? "You" : "AI Interviewer"}
                    </span>
                    {roundLabel && (
                        <span className="text-[11px] font-medium px-2.5 py-0.5 rounded-md bg-white/[0.06] text-slate-300 border border-white/[0.06]">
                            {roundLabel}
                        </span>
                    )}
                </div>

                <MarkdownBubble content={msg.content} isCandidate={isCandidate} />

                {hasProblemCard && problemCard && (
                    <div className="mt-3.5 p-4 rounded-xl bg-[#090D16] border border-cyan-500/25 space-y-3">
                        <div className="flex items-center justify-between gap-2">
                            <span className="text-sm font-semibold text-cyan-300">
                                {problemCard.title || "Challenge Brief"}
                            </span>
                            <span className="text-[10px] font-medium uppercase tracking-wide px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 border border-cyan-500/20">
                                {msg.requires_code ? "Coding Brief" : "Scenario Brief"}
                            </span>
                        </div>

                        {problemCard.statement && (
                            <p className="text-[13.5px] sm:text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">
                                {problemCard.statement}
                            </p>
                        )}

                        {problemCard.example && (
                            <div className="px-3.5 py-2.5 rounded-lg bg-[#0F172A] border border-white/[0.07] text-[13px] font-mono text-slate-300 whitespace-pre-wrap overflow-x-auto break-words">
                                {problemCard.example}
                            </div>
                        )}

                        {Array.isArray(problemCard.constraints) && problemCard.constraints.length > 0 && (
                            <ul className="space-y-1 text-xs text-slate-400 list-disc pl-4">
                                {problemCard.constraints.map((c, i) => (
                                    <li key={i}>{c}</li>
                                ))}
                            </ul>
                        )}
                    </div>
                )}

                {isInterviewer && msg.requires_code && !codingMode && onOpenCodeEditor && (
                    <div className="mt-3 pt-2.5 border-t border-white/[0.08] flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs text-cyan-300/90">
                            Write in any language · Python, Java, or C++ recommended.
                        </span>
                        <button
                            type="button"
                            onClick={onOpenCodeEditor}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-400/30 text-cyan-200 text-xs font-semibold transition-colors cursor-pointer"
                        >
                            <Code2 size={13} />
                            <span>Open Code Editor</span>
                        </button>
                    </div>
                )}
            </div>
        </div>
    );
});

ChatMessage.displayName = "ChatMessage";
