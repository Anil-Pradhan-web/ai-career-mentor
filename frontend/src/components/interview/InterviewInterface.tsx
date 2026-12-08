import React, { useState, useEffect, useRef, useCallback, Suspense, lazy } from "react";
import {
    Send, Code2, Clock, Volume2, VolumeX,
    Loader2, Bot, CheckCircle2,
    ArrowRight, Award, RotateCcw,
    Mic, Square, X
} from "lucide-react";
import { ChatMessage } from "./ChatMessage";
import { getWsBaseUrl } from "@/services/client";
import { useVoiceDictation, MAX_RECORDING_SECONDS } from "@/hooks/useVoiceDictation";

const MonacoEditor = lazy(() => import("@monaco-editor/react"));

const LiveTimer = React.memo(({ paused = false }: { paused?: boolean }) => {
    const [elapsed, setElapsed] = useState(0);
    useEffect(() => {
        if (paused) return;
        const t = setInterval(() => setElapsed(p => p + 1), 1000);
        return () => clearInterval(t);
    }, [paused]);
    return (
        <span style={{ fontSize: "0.85rem", color: "var(--fg-primary)", fontWeight: 700, fontVariantNumeric: "tabular-nums" }}>
            {Math.floor(elapsed / 60)}:{(elapsed % 60).toString().padStart(2, "0")}
        </span>
    );
});
LiveTimer.displayName = "LiveTimer";

const LANGUAGE_TEMPLATES: Record<string, string> = {
    python: "# Write your solution code here\ndef solution():\n    pass\n",
    javascript: "// Write your solution code here\nfunction solution() {\n    \n}\n",
    typescript: "// Write your solution code here\nfunction solution(): void {\n    \n}\n",
    java: "// Write your solution code here\nclass Solution {\n    public void solve() {\n        \n    }\n}\n",
    cpp: "// Write your solution code here\nclass Solution {\npublic:\n    void solve() {\n        \n    }\n};\n",
    go: "// Write your solution code here\npackage main\n\nfunc solve() {\n\n}\n",
    sql: "-- Write your SQL query here\nSELECT *\nFROM table_name;\n",
};

interface Props {
    initialSessionId?: string;
    role: string;
    company: any;
    onEnd: (score: number, feedback: string, scorecard?: any) => void;
    onBack?: () => void;
}

export default function InterviewInterface({
    initialSessionId,
    role,
    company,
    onEnd,
    onBack
}: Props) {
    const [messages, setMessages] = useState<any[]>([]);
    const [streamingMessage, setStreamingMessage] = useState("");
    const [inputVal, setInputVal] = useState("");
    const [codingMode, setCodingMode] = useState(false);
    const [codeVal, setCodeVal] = useState(LANGUAGE_TEMPLATES.python);
    const [language, setLanguage] = useState("python");
    const activeStarterRef = useRef<{ language: string; code: string }>({
        language: "python",
        code: LANGUAGE_TEMPLATES.python,
    });
    const isTemplateOrBlank = useCallback((val: string) => {
        const normalized = val.replace(/\r\n/g, "\n").trim();
        if (!normalized) return true;
        if (normalized === activeStarterRef.current.code.replace(/\r\n/g, "\n").trim()) return true;
        return Object.values(LANGUAGE_TEMPLATES).some((tpl) => tpl.replace(/\r\n/g, "\n").trim() === normalized);
    }, []);
    const isCodeSubmissionEmpty = isTemplateOrBlank(codeVal);
    const [isThinking, setIsThinking] = useState(false);
    const [isSpeaking, setIsSpeaking] = useState(false);
    const [isMuted, setIsMuted] = useState(false);
    const [questionCount, setQuestionCount] = useState(1);
    const [totalQuestions, setTotalQuestions] = useState(6);
    const [currentRequiresCode, setCurrentRequiresCode] = useState(false);
    const [connectionError, setConnectionError] = useState<string | null>(null);
    const [reconnectTrigger, setReconnectTrigger] = useState(0);
    const [wsReady, setWsReady] = useState(false);
    const [autoplayBlocked, setAutoplayBlocked] = useState(false);
    const [isInputBlocked, setIsInputBlocked] = useState(false);
    const [rateLimitMessage, setRateLimitMessage] = useState<string | null>(null);
    const [feedbackData, setFeedbackData] = useState<{
        score: number;
        feedback: string;
        scorecard?: any;
    } | null>(null);
    const [isConcluding, setIsConcluding] = useState(false);

    const wsRef = useRef<WebSocket | null>(null);
    const messageFeedRef = useRef<HTMLDivElement>(null);
    const textareaRef = useRef<HTMLTextAreaElement | null>(null);
    const currentAudioRef = useRef<HTMLAudioElement | null>(null);
    const audioQueueRef = useRef<Array<{ audio: string; format: string }>>([]);
    const isPlayingRef = useRef(false);
    const isMutedRef = useRef(isMuted);
    const messagesCountRef = useRef(0);
    const feedbackReceivedRef = useRef(false);
    const serverRejectedRef = useRef(false);
    const isCodeEmptyRef = useRef(isCodeSubmissionEmpty);

    const applyStarterFromProblemCard = useCallback((card: any) => {
        if (!card || !card.starter_code || !String(card.starter_code).trim()) return;
        const rawLang = String(card.starter_language || "python").toLowerCase();
        const resolvedLang = LANGUAGE_TEMPLATES[rawLang] ? rawLang : "python";
        const starter = `${String(card.starter_code).trimEnd()}\n`;
        activeStarterRef.current = { language: resolvedLang, code: starter };
        if (isCodeEmptyRef.current) {
            setLanguage(resolvedLang);
            setCodeVal(starter);
        }
    }, []);

    useEffect(() => {
        messagesCountRef.current = messages.length;
    }, [messages.length]);

    useEffect(() => {
        isCodeEmptyRef.current = isCodeSubmissionEmpty;
    }, [isCodeSubmissionEmpty]);

    const stopAudioPlayback = useCallback(() => {
        if (currentAudioRef.current) {
            currentAudioRef.current.onended = null;
            currentAudioRef.current.onerror = null;
            currentAudioRef.current.pause();
            currentAudioRef.current.src = "";
            currentAudioRef.current = null;
        }
        audioQueueRef.current = [];
        isPlayingRef.current = false;
        setIsSpeaking(false);
        setAutoplayBlocked(false);
    }, []);

    useEffect(() => {
        isMutedRef.current = isMuted;
        if (isMuted) {
            stopAudioPlayback();
        }
        if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
            try {
                wsRef.current.send(JSON.stringify({ type: "tts_preference", enabled: !isMuted }));
            } catch {
                // ignore transient send error
            }
        }
    }, [isMuted, stopAudioPlayback]);

    const isAtBottomRef = useRef(true);

    const handleFeedScroll = useCallback(() => {
        if (!messageFeedRef.current) return;
        const { scrollTop, scrollHeight, clientHeight } = messageFeedRef.current;
        isAtBottomRef.current = scrollHeight - (scrollTop + clientHeight) < 120;
    }, []);

    // Auto-scroll chat
    const scrollToBottom = useCallback((force = false) => {
        if (messageFeedRef.current && (force || isAtBottomRef.current)) {
            messageFeedRef.current.scrollTo({
                top: messageFeedRef.current.scrollHeight,
                behavior: "smooth"
            });
        }
    }, []);

    useEffect(() => {
        scrollToBottom(false);
    }, [messages, streamingMessage, feedbackData, scrollToBottom]);

    // Audio Playback Pipeline
    const processAudioQueue = useCallback(() => {
        if (isMutedRef.current) {
            audioQueueRef.current = [];
            isPlayingRef.current = false;
            setIsSpeaking(false);
            return;
        }

        if (isPlayingRef.current || audioQueueRef.current.length === 0) return;

        isPlayingRef.current = true;
        setIsSpeaking(true);

        const nextClip = audioQueueRef.current.shift();
        if (!nextClip?.audio) {
            isPlayingRef.current = false;
            setIsSpeaking(false);
            return;
        }

        const mime = nextClip.format === "wav" ? "audio/wav" : "audio/mp3";
        const audio = new Audio(`data:${mime};base64,${nextClip.audio}`);
        currentAudioRef.current = audio;

        const onFinished = () => {
            if (currentAudioRef.current !== audio) return;
            currentAudioRef.current = null;
            isPlayingRef.current = false;
            setIsSpeaking(false);
            processAudioQueue();
        };

        audio.onended = onFinished;
        audio.onerror = onFinished;

        audio.play()
            .then(() => {
                if (currentAudioRef.current === audio) {
                    setAutoplayBlocked(false);
                }
            })
            .catch((err) => {
                if (currentAudioRef.current !== audio) return;
                if (err?.name === "NotAllowedError") {
                    currentAudioRef.current = null;
                    isPlayingRef.current = false;
                    setIsSpeaking(false);
                    audioQueueRef.current.unshift(nextClip);
                    setAutoplayBlocked(true);
                    return;
                }
                onFinished();
            });
    }, []);

    const sessionIdRef = useRef<string>(initialSessionId || "");
    if (!sessionIdRef.current) {
        sessionIdRef.current = crypto.randomUUID();
    }

    const onEndRef = useRef(onEnd);
    useEffect(() => {
        onEndRef.current = onEnd;
    }, [onEnd]);

    const companyName = company?.name || "Tech Company";
    const companyStyle = company?.interviewStyle || "";
    const companyTier = company?.tier || "other";

    // WebSocket Initialization (40msStrictMode-safe debounce avoids phantom 1st WS close)
    useEffect(() => {
        let isCancelled = false;
        let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
        let activeWs: WebSocket | null = null;
        serverRejectedRef.current = false;
        setWsReady(false);
        setConnectionError(null);
        setRateLimitMessage(null);

        const connectTimer = setTimeout(() => {
            if (isCancelled) return;
            const token = localStorage.getItem("token") || "";
            const preferredProvider = localStorage.getItem("preferred_provider") || "groq";

            const wsBase = getWsBaseUrl();
            const wsUrl = `${wsBase}/interview/ws/${sessionIdRef.current}?` +
                `role=${encodeURIComponent(role)}&` +
                `company=${encodeURIComponent(companyName)}&` +
                `company_style=${encodeURIComponent(companyStyle)}&` +
                `company_tier=${encodeURIComponent(companyTier)}&` +
                `provider=${encodeURIComponent(preferredProvider)}&` +
                `tts_enabled=${encodeURIComponent(String(!isMutedRef.current))}`;

            const protocols = token ? ["access_token", token] : undefined;
            let usedSubprotocolAuth = Boolean(protocols);
            let ws: WebSocket;
            try {
                ws = protocols ? new WebSocket(wsUrl, protocols) : new WebSocket(wsUrl);
            } catch {
                usedSubprotocolAuth = false;
                ws = new WebSocket(wsUrl);
            }
            activeWs = ws;
            wsRef.current = ws;

            ws.onopen = () => {
                if (isCancelled) {
                    try { ws.close(); } catch {}
                    return;
                }
                if (!usedSubprotocolAuth && token) {
                    try {
                        ws.send(JSON.stringify({ type: "auth", token }));
                    } catch {}
                }
                setWsReady(true);
                setConnectionError(null);
                heartbeatTimer = setInterval(() => {
                    if (ws.readyState === WebSocket.OPEN) {
                        try {
                            ws.send("__ping__");
                        } catch {
                            // ignore send errors on closing socket
                        }
                    }
                }, 25000);
            };

            ws.onmessage = (event) => {
                if (isCancelled) return;
                if (event.data === "__pong__") return;
                try {
                    const data = JSON.parse(event.data);

                    // Hydrate session history & progress on reconnect/refresh
                    if (data.role === "system" && data.type === "session_resume") {
                        setStreamingMessage("");
                        setIsThinking(false);
                        setConnectionError(null);
                        const resumedMessages = Array.isArray(data.messages) ? data.messages : [];
                        messagesCountRef.current = resumedMessages.length;
                        setMessages(resumedMessages);
                        if (data.question_number) setQuestionCount(data.question_number);
                        if (data.total_questions) setTotalQuestions(data.total_questions);
                        setCurrentRequiresCode(Boolean(data.requires_code));
                        if (data.problem_card) {
                            applyStarterFromProblemCard(data.problem_card);
                        }
                        if (typeof data.requires_code === "boolean" && isCodeEmptyRef.current) {
                            setCodingMode(data.requires_code);
                        }
                        if (data.completed) {
                            feedbackReceivedRef.current = true;
                            setIsConcluding(true);
                            setIsInputBlocked(true);
                            setCodingMode(false);
                            setFeedbackData({
                                score: data.score !== undefined && data.score !== null ? data.score : 0,
                                feedback: data.feedback || "",
                                scorecard: data.scorecard || null,
                            });
                        } else {
                            feedbackReceivedRef.current = false;
                            setIsConcluding(false);
                            setIsInputBlocked(false);
                        }
                        return;
                    }

                    // Handle text streaming fragments
                    if (data.role === "interviewer_stream") {
                        const chunk = data.content || data.fragment;
                        if (chunk) {
                            setIsThinking(false);
                            setStreamingMessage(prev => prev + chunk);
                        }
                        return;
                    }

                    // Handle Edge-TTS audio voice fragments exclusively (no browser speech fallback)
                    if (data.role === "interviewer" && data.audio) {
                        if (!isMutedRef.current) {
                            audioQueueRef.current.push({ audio: data.audio, format: data.format || "mp3" });
                            processAudioQueue();
                        }
                        return;
                    }

                    // Handle complete question or concluding turns
                    if (data.role === "interviewer" && (data.type === "question" || data.type === "concluding")) {
                        setStreamingMessage("");
                        setIsThinking(false);
                        setMessages(prev => {
                            const next = [...prev, data];
                            messagesCountRef.current = next.length;
                            return next;
                        });
                        if (data.question_number) setQuestionCount(data.question_number);
                        if (data.total_questions) setTotalQuestions(data.total_questions);
                        const needsCode = data.type === "question" && Boolean(data.requires_code);
                        setCurrentRequiresCode(needsCode);
                        if (data.type === "question" && data.problem_card) {
                            applyStarterFromProblemCard(data.problem_card);
                        }
                        if (data.type === "concluding") {
                            setIsConcluding(true);
                            setIsInputBlocked(true);
                            setCodingMode(false);
                        } else {
                            if (needsCode) {
                                setCodingMode(true);
                            } else if (!data.is_follow_up) {
                                setCodingMode(false);
                                activeStarterRef.current = { language: "python", code: LANGUAGE_TEMPLATES.python };
                                isCodeEmptyRef.current = true;
                                setLanguage("python");
                                setCodeVal(LANGUAGE_TEMPLATES.python);
                            }
                            setIsInputBlocked(false);
                        }
                        return;
                    }

                    // Handle final 360 feedback scorecard frame
                    if (data.type === "feedback" || data.scorecard) {
                        feedbackReceivedRef.current = true;
                        setStreamingMessage("");
                        setIsThinking(false);
                        setIsInputBlocked(true);
                        setIsConcluding(true);
                        setCodingMode(false);
                        const finalScore = data.score !== undefined ? data.score : (data.scorecard?.overall_score ?? 0);
                        const feedbackContent = data.content || "";
                        setFeedbackData({
                            score: finalScore,
                            feedback: feedbackContent,
                            scorecard: data.scorecard,
                        });
                        return;
                    }

                    // System messages
                    if (data.role === "system") {
                        if (data.type === "rate_limit") {
                            serverRejectedRef.current = true;
                            setRateLimitMessage(data.content);
                            setIsInputBlocked(true);
                        } else if (data.type === "error") {
                            serverRejectedRef.current = true;
                            setConnectionError(data.content);
                            setIsInputBlocked(true);
                        } else if (data.content?.includes("concluding")) {
                            setIsInputBlocked(true);
                        }
                    }
                } catch (err) {
                    console.error("WS message parse error:", err);
                }
            };

            ws.onerror = (err) => {
                if (isCancelled) return;
                console.error("WS error:", err);
                if (!serverRejectedRef.current) {
                    setConnectionError("Unable to connect to the interview server. Please check your network or try reconnecting.");
                }
            };

            ws.onclose = () => {
                if (heartbeatTimer) {
                    clearInterval(heartbeatTimer);
                    heartbeatTimer = null;
                }
                if (isCancelled) return;
                setWsReady(false);
                setIsThinking(false);
                if (feedbackReceivedRef.current) {
                    setConnectionError(null);
                } else {
                    setIsConcluding(false);
                    setStreamingMessage("");
                    if (serverRejectedRef.current) {
                        setIsInputBlocked(true);
                    } else if (messagesCountRef.current === 0) {
                        setConnectionError("Connection closed before interview started.");
                    } else {
                        setConnectionError("Connection interrupted. Click Resume Session to continue from where you left off.");
                        setIsInputBlocked(true);
                    }
                }
            };
        }, 40);

        return () => {
            isCancelled = true;
            clearTimeout(connectTimer);
            if (heartbeatTimer) {
                clearInterval(heartbeatTimer);
            }
            stopAudioPlayback();
            if (activeWs) {
                activeWs.onopen = null;
                activeWs.onmessage = null;
                activeWs.onerror = null;
                activeWs.onclose = null;
                if (activeWs.readyState === WebSocket.OPEN || activeWs.readyState === WebSocket.CONNECTING) {
                    try { activeWs.close(); } catch {}
                }
            }
        };
    }, [initialSessionId, role, companyName, companyStyle, companyTier, reconnectTrigger, processAudioQueue, stopAudioPlayback, applyStarterFromProblemCard]);

    const handleLanguageChange = (nextLang: string) => {
        setLanguage(nextLang);
        if (isTemplateOrBlank(codeVal)) {
            const problemMatch = activeStarterRef.current.language === nextLang ? activeStarterRef.current.code : "";
            setCodeVal(problemMatch || LANGUAGE_TEMPLATES[nextLang] || "");
        }
    };

    const handleResetEditor = () => {
        const problemMatch = activeStarterRef.current.language === language ? activeStarterRef.current.code : "";
        setCodeVal(problemMatch || LANGUAGE_TEMPLATES[language] || "");
    };

    const isInterviewEnded = isConcluding || Boolean(feedbackData);
    const isInputUnavailable = isInterviewEnded || isInputBlocked;

    const handleTranscriptAppend = useCallback((chunk: string) => {
        const cleanChunk = chunk.trim();
        if (!cleanChunk) return;

        const el = textareaRef.current;
        const hasFocusedSelection =
            typeof document !== "undefined" &&
            document.activeElement === el &&
            el !== null &&
            typeof el.selectionStart === "number" &&
            typeof el.selectionEnd === "number";

        let nextCaretPos: number | null = null;
        setInputVal((prev) => {
            if (hasFocusedSelection && el) {
                const start = el.selectionStart;
                const end = el.selectionEnd;
                const before = prev.slice(0, start);
                const after = prev.slice(end);
                const needsLeadingSpace = before.length > 0 && !/\s$/.test(before);
                const needsTrailingSpace = after.length > 0 && !/^\s/.test(after);
                const inserted =
                    (needsLeadingSpace ? " " : "") +
                    cleanChunk +
                    (needsTrailingSpace ? " " : "");
                const combined = (before + inserted + after).slice(0, 12000);
                nextCaretPos = Math.min(combined.length, before.length + inserted.length);
                return combined;
            }
            const separator = prev.length > 0 && !/\s$/.test(prev) ? " " : "";
            const combined = (prev + separator + cleanChunk).slice(0, 12000);
            nextCaretPos = combined.length;
            return combined;
        });

        requestAnimationFrame(() => {
            const target = textareaRef.current;
            if (!target) return;
            if (nextCaretPos !== null) {
                try {
                    target.focus();
                    target.setSelectionRange(nextCaretPos, nextCaretPos);
                } catch {
                    // ignore selection errors if element unmounted or readonly
                }
            }
        });
    }, []);

    const dictation = useVoiceDictation({
        role,
        company: companyName,
        disabled: isInputUnavailable,
        onBeforeStart: stopAudioPlayback,
        onTranscript: handleTranscriptAppend,
    });

    const hasEditedCode = codingMode && !isCodeSubmissionEmpty && Boolean(codeVal.trim());
    const canSubmitAnswer =
        wsReady &&
        !isInterviewEnded &&
        !isInputBlocked &&
        dictation.status === "idle" &&
        (Boolean(inputVal.trim()) || hasEditedCode);

    // Unified submission: sends text explanation + edited code together whenever coding editor has code
    const handleUnifiedSubmit = () => {
        const text = inputVal.trim();
        if (!canSubmitAnswer || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

        if (dictation.status !== "idle") {
            dictation.cancelRecording();
        }
        stopAudioPlayback();

        let fullSubmission = text;
        if (hasEditedCode) {
            const codeMarkdown = `\`\`\`${language}\n${codeVal.trimEnd()}\n\`\`\``;
            fullSubmission = text ? `${text}\n\n${codeMarkdown}` : codeMarkdown;
        }

        setMessages(prev => {
            const next = [...prev, { role: "candidate", content: fullSubmission }];
            messagesCountRef.current = next.length;
            return next;
        });
        setInputVal("");
        setIsThinking(true);
        setIsInputBlocked(true);
        scrollToBottom(true);

        wsRef.current.send(fullSubmission);
    };

    // Conclude Interview and Transition to Scorecard when user clicks button
    const handleViewScorecard = () => {
        if (!feedbackData) return;
        stopAudioPlayback();
        onEndRef.current(feedbackData.score, feedbackData.feedback, feedbackData.scorecard);
    };

    // Wrap Up Early
    const handleConcludeEarly = () => {
        if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;

        stopAudioPlayback();

        setCodingMode(false);
        setIsInputBlocked(true);
        setIsConcluding(true);
        wsRef.current.send(JSON.stringify({ action: "conclude_early" }));
    };

    const wordCount = inputVal.trim() ? inputVal.trim().split(/\s+/).filter(Boolean).length : 0;

    return (
        <div className="flex flex-col min-h-[620px] lg:h-[calc(100dvh-5.75rem)] rounded-2xl border border-white/[0.08] bg-[#0B1120] lg:overflow-hidden shadow-2xl">
            {/* Top Controls & Status Bar */}
            <div className="px-4 sm:px-6 py-3 bg-[#0F172A] border-b border-white/[0.08] flex flex-wrap items-center justify-between gap-3 shrink-0">
                {/* Left: Role & Company Context */}
                <div className="flex items-center gap-3 min-w-0">
                    <div className="w-9 h-9 rounded-xl bg-blue-500/15 border border-blue-500/25 flex items-center justify-center text-blue-400 shrink-0">
                        <Bot size={18} />
                    </div>
                    <div className="min-w-0">
                        <span className="block text-sm sm:text-base font-semibold text-slate-100 truncate">
                            {role} Interview
                        </span>
                        <span className="block text-xs text-slate-400 truncate">
                            {companyName}
                        </span>
                    </div>
                </div>

                {/* Center: Live Turn Status, Round Progress & Timer */}
                <div className="flex items-center gap-3 sm:gap-4 flex-wrap">
                    <div aria-live="polite" className="flex items-center gap-2 px-2.5 py-1 rounded-full bg-white/[0.04] border border-white/[0.07] text-xs font-medium">
                        {isSpeaking ? (
                            <>
                                <span className="w-2 h-2 rounded-full bg-blue-400 animate-pulse" />
                                <span className="text-blue-300">Interviewer speaking</span>
                            </>
                        ) : isThinking ? (
                            <>
                                <Loader2 size={12} className="animate-spin text-amber-400" />
                                <span className="text-amber-300">Evaluating answer...</span>
                            </>
                        ) : feedbackData ? (
                            <>
                                <CheckCircle2 size={12} className="text-emerald-400" />
                                <span className="text-emerald-300">Completed</span>
                            </>
                        ) : rateLimitMessage ? (
                            <>
                                <span className="w-2 h-2 rounded-full bg-amber-400" />
                                <span className="text-amber-300">Cooldown active</span>
                            </>
                        ) : connectionError ? (
                            <>
                                <span className="w-2 h-2 rounded-full bg-rose-400" />
                                <span className="text-rose-300">Disconnected</span>
                            </>
                        ) : isConcluding ? (
                            <>
                                <Loader2 size={12} className="animate-spin text-blue-400" />
                                <span className="text-blue-300">Finalizing...</span>
                            </>
                        ) : (
                            <>
                                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                                <span className="text-emerald-300">Your turn</span>
                            </>
                        )}
                    </div>

                    <div className="flex items-center gap-2 text-xs font-semibold text-slate-300">
                        <span>
                            Question <span className="text-blue-400">{Math.min(questionCount, totalQuestions)}</span> of {totalQuestions}
                        </span>
                        <div className="hidden sm:flex items-center gap-1" aria-hidden="true">
                            {Array.from({ length: totalQuestions }).map((_, i) => (
                                <span
                                    key={i}
                                    className={`h-1.5 rounded-full transition-all ${
                                        i + 1 < questionCount
                                            ? "w-3 bg-emerald-400"
                                            : i + 1 === questionCount
                                                ? "w-4 bg-blue-400"
                                                : "w-2 bg-slate-700"
                                    }`}
                                />
                            ))}
                        </div>
                    </div>

                    <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#141E33] border border-white/[0.08]">
                        <Clock size={13} className="text-slate-400" />
                        <LiveTimer paused={isInterviewEnded} />
                    </div>
                </div>

                {/* Right Actions: Voice Toggle, Code Editor Toggle (hidden once finished), Finish / Review */}
                <div className="flex items-center gap-2 flex-wrap">
                    {autoplayBlocked && !isMuted && (
                        <button
                            type="button"
                            onClick={() => {
                                setAutoplayBlocked(false);
                                processAudioQueue();
                            }}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-400/40 bg-amber-500/15 text-amber-200 text-xs font-medium hover:bg-amber-500/25 transition-colors cursor-pointer"
                        >
                            <Volume2 size={14} />
                            <span>Tap to Play Voice</span>
                        </button>
                    )}
                    <button
                        type="button"
                        aria-pressed={isMuted}
                        onClick={() => setIsMuted(!isMuted)}
                        title={isMuted ? "Turn interviewer voice on" : "Mute interviewer voice"}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors cursor-pointer ${
                            isMuted
                                ? "bg-rose-500/10 border-rose-500/30 text-rose-300 hover:bg-rose-500/20"
                                : "bg-slate-800/80 border-white/10 text-slate-200 hover:bg-slate-700/80"
                        }`}
                    >
                        {isMuted ? <VolumeX size={14} /> : <Volume2 size={14} />}
                        <span>{isMuted ? "Muted" : "Voice On"}</span>
                    </button>

                    {!isInterviewEnded && (
                        <button
                            type="button"
                            onClick={() => setCodingMode(!codingMode)}
                            title={codingMode ? "Hide solution code editor" : "Open solution code editor"}
                            className={`relative inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors cursor-pointer ${
                                codingMode
                                    ? "bg-blue-600/20 border-blue-500/50 text-blue-300"
                                    : currentRequiresCode
                                        ? "bg-cyan-500/15 border-cyan-400/40 text-cyan-200 hover:bg-cyan-500/25"
                                        : "bg-slate-800/80 border-white/10 text-slate-200 hover:bg-slate-700/80"
                            }`}
                        >
                            <Code2 size={14} />
                            <span>{codingMode ? "Hide Code" : "Code Editor"}</span>
                            {currentRequiresCode && !codingMode && (
                                <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse" />
                            )}
                        </button>
                    )}

                    {feedbackData ? (
                        <button
                            type="button"
                            onClick={handleViewScorecard}
                            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-gradient-to-r from-blue-600 to-indigo-600 hover:brightness-110 text-white text-xs font-semibold shadow-lg shadow-blue-600/25 cursor-pointer"
                            title="Open your final performance scorecard"
                        >
                            <Award size={14} />
                            <span>End &amp; Review Scorecard</span>
                            <ArrowRight size={13} />
                        </button>
                    ) : isConcluding ? (
                        <button
                            type="button"
                            disabled
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 border border-white/10 text-slate-300 text-xs font-medium opacity-80"
                        >
                            <Loader2 size={13} className="animate-spin" />
                            <span>Preparing Scorecard...</span>
                        </button>
                    ) : (
                        <button
                            type="button"
                            onClick={handleConcludeEarly}
                            disabled={isInputBlocked || messages.length < 2}
                            title={messages.length < 2 ? "Submit at least one answer before finishing early" : "End interview early and review your scorecard"}
                            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/30 text-rose-300 text-xs font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                        >
                            <span>End &amp; Review</span>
                        </button>
                    )}
                </div>
            </div>

            {/* Top Completion Action Bar (shown cleanly above transcript once interview ends) */}
            {isInterviewEnded && (
                <div className="px-5 py-3 bg-gradient-to-r from-blue-600/15 via-indigo-600/10 to-slate-900 border-b border-blue-500/25 flex flex-wrap items-center justify-between gap-3 shrink-0">
                    {feedbackData ? (
                        <>
                            <div className="flex items-center gap-2.5 text-sm text-slate-100 font-medium">
                                <CheckCircle2 size={17} className="text-emerald-400 shrink-0" />
                                <span>Interview finished — click to end this session and view your scorecard.</span>
                            </div>
                            <button
                                type="button"
                                onClick={handleViewScorecard}
                                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs sm:text-sm font-semibold shadow-md shadow-blue-600/25 cursor-pointer"
                            >
                                <span>End &amp; Review Scorecard</span>
                                <ArrowRight size={15} />
                            </button>
                        </>
                    ) : (
                        <div className="flex items-center gap-2.5 text-xs sm:text-sm text-blue-200 font-medium">
                            <Loader2 size={16} className="animate-spin text-blue-400 shrink-0" />
                            <span>Interview complete — assembling your performance scorecard...</span>
                        </div>
                    )}
                </div>
            )}

            {/* Rate Limit Warning if reached */}
            {rateLimitMessage && (
                <div role="alert" className="px-5 py-2.5 bg-rose-500/15 border-b border-rose-500/40 text-rose-200 text-xs font-medium shrink-0">
                    {rateLimitMessage}
                </div>
            )}

            {/* Main Area: Two-Column Split Arena (Left: AI Interviewer | Right: Large Candidate Box + Code) */}
            <div className="flex-1 flex flex-col lg:flex-row lg:min-h-0 lg:overflow-hidden">
                {/* Left Column: AI Interviewer & Conversation Feed */}
                <div
                    className={`flex flex-col min-h-0 lg:overflow-hidden bg-[#0B1120] ${
                        isInterviewEnded
                            ? "flex-1 w-full"
                            : "max-h-[460px] lg:max-h-none lg:w-[55%] lg:flex-none lg:border-r lg:border-white/[0.08]"
                    }`}
                >
                    <div
                        ref={messageFeedRef}
                        onScroll={handleFeedScroll}
                        onWheel={(e) => e.stopPropagation()}
                        className="flex-1 overflow-y-auto overscroll-contain min-h-0 px-4 sm:px-7 py-5 sm:py-6"
                    >
                        <div className={`${isInterviewEnded ? "max-w-4xl" : "max-w-full"} mx-auto w-full flex flex-col`}>
                            {messages.length === 0 && !connectionError && !rateLimitMessage && !streamingMessage && (
                                <div className="my-16 flex flex-col items-center justify-center text-center gap-3 text-slate-400">
                                    <div className="w-11 h-11 rounded-xl bg-blue-500/15 border border-blue-500/25 flex items-center justify-center text-blue-400">
                                        <Loader2 size={21} className="animate-spin" />
                                    </div>
                                    <div className="text-base font-medium text-slate-200">
                                        Preparing your {companyName} interviewer...
                                    </div>
                                    <div className="text-sm text-slate-400 max-w-md">
                                        Question 1 will appear here shortly. Type your answers or write code in the workspace on the right.
                                    </div>
                                </div>
                            )}

                            {messages.length === 0 && (connectionError || rateLimitMessage) && !feedbackData && (
                                <div className="my-10 mx-auto max-w-md w-full p-6 rounded-2xl bg-rose-500/[0.07] border border-rose-500/25 text-center space-y-3">
                                    <div className="w-11 h-11 rounded-full bg-rose-500/15 text-rose-400 flex items-center justify-center mx-auto">
                                        <RotateCcw size={20} />
                                    </div>
                                    <h4 className="text-base font-semibold text-slate-100">
                                        {rateLimitMessage ? "Cooldown Active" : "Unable to Connect"}
                                    </h4>
                                    <p className="text-xs text-slate-300 leading-relaxed">
                                        {rateLimitMessage || connectionError}
                                    </p>
                                    <div className="flex items-center justify-center gap-2.5 pt-1">
                                        {!rateLimitMessage && (
                                            <button
                                                type="button"
                                                onClick={() => setReconnectTrigger(p => p + 1)}
                                                className="btn btn-primary btn-sm"
                                            >
                                                <RotateCcw size={13} /> Retry Connection
                                            </button>
                                        )}
                                        {onBack && (
                                            <button
                                                type="button"
                                                onClick={onBack}
                                                className="btn btn-secondary btn-sm"
                                            >
                                                Back to Setup
                                            </button>
                                        )}
                                    </div>
                                </div>
                            )}

                            {messages.map((m, idx) => (
                                <ChatMessage
                                    key={idx}
                                    msg={m}
                                    codingMode={codingMode}
                                    isSpeaking={isSpeaking && idx === messages.length - 1}
                                    onOpenCodeEditor={!isInterviewEnded ? () => setCodingMode(true) : undefined}
                                />
                            ))}

                            {/* Real-time Streaming message */}
                            {streamingMessage && (
                                <ChatMessage
                                    msg={{ role: "interviewer", content: streamingMessage }}
                                    codingMode={codingMode}
                                    isSpeaking={isSpeaking}
                                />
                            )}

                            {/* Mid-interview Reconnect Banner */}
                            {messages.length > 0 && connectionError && !feedbackData && (
                                <div className="mt-3 p-3.5 rounded-xl bg-rose-500/10 border border-rose-500/30 flex flex-wrap items-center justify-between gap-3">
                                    <span className="text-xs text-slate-200">
                                        {connectionError}
                                    </span>
                                    <div className="flex items-center gap-2">
                                        <button
                                            type="button"
                                            onClick={() => setReconnectTrigger(p => p + 1)}
                                            className="btn btn-primary btn-sm"
                                        >
                                            <RotateCcw size={12} /> Resume Session
                                        </button>
                                        {onBack && (
                                            <button
                                                type="button"
                                                onClick={onBack}
                                                className="btn btn-secondary btn-sm"
                                            >
                                                Back to Setup
                                            </button>
                                        )}
                                    </div>
                                </div>
                            )}

                            {/* Thinking skeleton */}
                            {isThinking && (
                                <div className="flex items-center gap-2.5 px-3 py-2 text-slate-400 text-sm font-medium">
                                    <Loader2 size={16} className="animate-spin text-blue-400" />
                                    <span>Reviewing your answer and preparing the next question...</span>
                                </div>
                            )}
                        </div>
                    </div>
                </div>

                {/* Right Column: Large Candidate Response Box & Optional Code Editor (hidden cleanly after Q6 ends) */}
                {!isInterviewEnded && (
                    <div className="flex-1 lg:w-[45%] lg:flex-none flex flex-col lg:min-h-0 bg-[#0D1322] border-t lg:border-t-0 border-white/[0.08]">
                        {codingMode && (
                            <div
                                onWheel={(e) => e.stopPropagation()}
                                className="h-[280px] lg:h-auto lg:flex-[3] lg:min-h-[220px] flex flex-col bg-[#1e1e1e] overflow-hidden border-b border-white/[0.08]"
                            >
                                {/* Editor Header Toolbar */}
                                <div className="px-4 py-2.5 bg-[#252526] border-b border-[#333333] flex flex-wrap items-center justify-between gap-2 shrink-0">
                                    <div className="flex items-center gap-2.5">
                                        <Code2 size={16} className="text-cyan-400" />
                                        <span className="text-xs font-semibold text-slate-200">
                                            Solution Code
                                        </span>
                                        <select
                                            aria-label="Solution programming language"
                                            value={language}
                                            onChange={(e) => handleLanguageChange(e.target.value)}
                                            className="bg-[#1e1e1e] text-slate-200 border border-[#3c3c3c] rounded px-2 py-1 text-xs cursor-pointer"
                                            title="Python, Java, or C++ recommended (any language welcome)"
                                        >
                                            <option value="python">Python (Recommended)</option>
                                            <option value="java">Java (Recommended)</option>
                                            <option value="cpp">C++ (Recommended)</option>
                                            <option value="javascript">JavaScript</option>
                                            <option value="typescript">TypeScript</option>
                                            <option value="go">Go</option>
                                            <option value="sql">SQL</option>
                                        </select>
                                    </div>

                                    <div className="flex items-center gap-2">
                                        <button
                                            type="button"
                                            onClick={handleResetEditor}
                                            className="text-xs text-slate-400 hover:text-slate-200 px-2 py-1 cursor-pointer"
                                        >
                                            Reset
                                        </button>
                                        <button
                                            type="button"
                                            onClick={() => setCodeVal("")}
                                            className="text-xs text-slate-400 hover:text-slate-200 px-2 py-1 cursor-pointer"
                                        >
                                            Clear
                                        </button>
                                    </div>
                                </div>

                                {/* Lazy-Loaded Monaco Editor Instance */}
                                <div className="flex-1 relative min-h-0">
                                    <Suspense
                                        fallback={
                                            <div className="h-full flex items-center justify-center text-slate-400 text-xs gap-2">
                                                <Loader2 size={16} className="animate-spin" />
                                                <span>Loading code editor...</span>
                                            </div>
                                        }
                                    >
                                        <MonacoEditor
                                            height="100%"
                                            language={language}
                                            theme="vs-dark"
                                            value={codeVal}
                                            onChange={(val?: string) => setCodeVal(val || "")}
                                            options={{
                                                minimap: { enabled: false },
                                                fontSize: 14,
                                                lineNumbers: "on",
                                                scrollBeyondLastLine: false,
                                                automaticLayout: true,
                                                tabSize: 4,
                                                wordWrap: "on"
                                            }}
                                        />
                                    </Suspense>
                                </div>
                            </div>
                        )}

                        {/* Candidate Answer Box */}
                        <div className={`${codingMode ? "min-h-[190px] lg:flex-[2] lg:min-h-[150px]" : "min-h-[220px] flex-1 lg:min-h-0"} flex flex-col p-4 sm:p-5 gap-3 overflow-hidden`}>
                            <div className="flex flex-wrap items-center justify-between gap-2 shrink-0">
                                <span className="text-sm font-semibold text-slate-100">
                                    {codingMode ? "Explanation & Approach Notes" : "Your Response"}
                                </span>
                                <div className="flex items-center gap-2">
                                    {dictation.isBrowserSpeechSupported && (
                                        <div
                                            role="group"
                                            aria-label="Voice dictation engine"
                                            className="inline-flex items-center rounded-lg border border-white/10 bg-[#070B13] p-0.5 text-[11px]"
                                        >
                                            <button
                                                type="button"
                                                aria-pressed={dictation.engine === "cloud"}
                                                onClick={() => dictation.switchEngine("cloud")}
                                                disabled={dictation.status === "transcribing"}
                                                title="AI Mic (Groq Whisper + Gemini failover — best technical accuracy)"
                                                className={`px-2 py-0.5 rounded-md font-medium transition-colors cursor-pointer disabled:opacity-50 ${
                                                    dictation.engine === "cloud"
                                                        ? "bg-blue-600/30 text-blue-200 border border-blue-500/40"
                                                        : "text-slate-400 hover:text-slate-200"
                                                }`}
                                            >
                                                AI Mic
                                            </button>
                                            <button
                                                type="button"
                                                aria-pressed={dictation.engine === "browser"}
                                                onClick={() => dictation.switchEngine("browser")}
                                                disabled={dictation.status === "transcribing"}
                                                title="Live Browser dictation (instant streaming on Chrome/Edge)"
                                                className={`px-2 py-0.5 rounded-md font-medium transition-colors cursor-pointer disabled:opacity-50 ${
                                                    dictation.engine === "browser"
                                                        ? "bg-blue-600/30 text-blue-200 border border-blue-500/40"
                                                        : "text-slate-400 hover:text-slate-200"
                                                }`}
                                            >
                                                Live
                                            </button>
                                        </div>
                                    )}
                                    <span className="text-xs text-slate-400">
                                        {isInputBlocked
                                            ? "Waiting for interviewer..."
                                            : codingMode
                                                ? "Code + notes send together"
                                                : `Question ${Math.min(questionCount, totalQuestions)} of ${totalQuestions}`}
                                    </span>
                                </div>
                            </div>

                            {dictation.status === "recording" && (
                                <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs shrink-0">
                                    <div className="flex items-center gap-2.5 min-w-0">
                                        <span className="w-2 h-2 rounded-full bg-rose-400 animate-pulse shrink-0" aria-hidden="true" />
                                        <span className="font-semibold text-rose-200">
                                            {dictation.engine === "browser" ? "Listening live..." : "Recording answer..."}
                                        </span>
                                        {dictation.engine === "cloud" && (
                                            <div
                                                aria-hidden="true"
                                                className="w-16 h-1.5 rounded-full bg-slate-800 overflow-hidden"
                                            >
                                                <div
                                                    className="h-full bg-gradient-to-r from-emerald-400 to-cyan-400 transition-all duration-75"
                                                    style={{ width: `${Math.max(8, Math.round(dictation.audioLevel * 100))}%` }}
                                                />
                                            </div>
                                        )}
                                        <span
                                            className={`tabular-nums font-mono font-semibold ${
                                                dictation.isNearLimit ? "text-amber-300" : "text-slate-300"
                                            }`}
                                        >
                                            {Math.floor(dictation.elapsedSeconds / 60)}:
                                            {(dictation.elapsedSeconds % 60).toString().padStart(2, "0")} /{" "}
                                            {Math.floor(MAX_RECORDING_SECONDS / 60)}:
                                            {(MAX_RECORDING_SECONDS % 60).toString().padStart(2, "0")}
                                        </span>
                                        {dictation.isNearLimit && (
                                            <span className="text-amber-300 font-medium hidden sm:inline">
                                                ({MAX_RECORDING_SECONDS - dictation.elapsedSeconds}s left)
                                            </span>
                                        )}
                                    </div>
                                    <span className="text-[11px] text-slate-300">
                                        Click Stop when done
                                    </span>
                                </div>
                            )}

                            {dictation.status === "transcribing" && (
                                <div aria-live="polite" className="flex items-center gap-2 px-3 py-2 rounded-xl bg-blue-500/10 border border-blue-500/30 text-xs text-blue-200 shrink-0">
                                    <Loader2 size={14} className="animate-spin text-blue-400 shrink-0" />
                                    <span>Converting speech to editable text...</span>
                                </div>
                            )}

                            {dictation.interimText && dictation.status === "recording" && (
                                <div aria-live="polite" className="px-3 py-1.5 rounded-lg bg-slate-800/70 border border-white/10 text-xs text-slate-300 italic truncate shrink-0">
                                    {dictation.interimText}
                                </div>
                            )}

                            {dictation.errorMessage && (
                                <div role="alert" className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200 shrink-0">
                                    <span>{dictation.errorMessage}</span>
                                    <button
                                        type="button"
                                        onClick={dictation.clearError}
                                        aria-label="Dismiss voice notice"
                                        className="p-1 text-amber-300 hover:text-white cursor-pointer shrink-0"
                                    >
                                        <X size={13} />
                                    </button>
                                </div>
                            )}

                            <textarea
                                ref={textareaRef}
                                aria-label="Your interview answer"
                                aria-describedby="voice-dictation-hint"
                                onWheel={(e) => e.stopPropagation()}
                                value={inputVal}
                                onChange={(e) => setInputVal(e.target.value)}
                                onKeyDown={(e) => {
                                    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
                                        e.preventDefault();
                                        handleUnifiedSubmit();
                                    }
                                }}
                                placeholder={
                                    isInputBlocked
                                        ? "Please wait for the next prompt..."
                                        : codingMode
                                            ? "Type or click Speak Answer to explain your approach, complexity, or ask clarifying questions..."
                                            : "Type or click Speak Answer below — spoken text lands here so you can edit before sending."
                                }
                                disabled={isInputBlocked}
                                className="flex-1 w-full rounded-xl bg-[#070B13] text-slate-100 placeholder:text-slate-500 border border-white/15 focus:outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-500/25 px-4 py-3.5 text-[15px] leading-relaxed resize-none overflow-y-auto disabled:opacity-60"
                            />

                            <div className="flex flex-wrap items-center justify-between gap-2.5 shrink-0">
                                <div className="text-xs text-slate-400 min-w-0">
                                    {wordCount > 0 ? (
                                        <span className={inputVal.length > 12000 ? "text-amber-300" : ""}>
                                            <strong className="text-slate-200">{wordCount}</strong> words · {inputVal.length.toLocaleString()} / 12,000 chars
                                        </span>
                                    ) : (
                                        <span id="voice-dictation-hint">
                                            Ctrl + Enter to send · Voice transcribes into box without saving audio
                                        </span>
                                    )}
                                </div>

                                <div className="flex items-center gap-2 flex-wrap">
                                    {(dictation.isCloudRecordingSupported || dictation.isBrowserSpeechSupported) && (
                                        dictation.status === "recording" ? (
                                            <>
                                                <button
                                                    type="button"
                                                    onClick={dictation.cancelRecording}
                                                    aria-label="Discard voice recording"
                                                    title="Cancel & discard recording (uses 0 API quota)"
                                                    className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3 py-2 rounded-xl border border-white/15 bg-slate-800/90 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-colors cursor-pointer"
                                                >
                                                    <X size={14} />
                                                    <span>Cancel</span>
                                                </button>
                                                <button
                                                    type="button"
                                                    onClick={dictation.stopRecording}
                                                    aria-pressed={true}
                                                    title="Stop early and transcribe into answer box"
                                                    className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3.5 py-2 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold shadow-md shadow-rose-600/25 transition-colors cursor-pointer"
                                                >
                                                    <Square size={12} fill="currentColor" />
                                                    <span>Stop &amp; Transcribe</span>
                                                </button>
                                            </>
                                        ) : (
                                            <button
                                                type="button"
                                                onClick={dictation.startRecording}
                                                disabled={isInputUnavailable || dictation.status === "transcribing"}
                                                aria-pressed={false}
                                                title={
                                                    dictation.engine === "browser"
                                                        ? "Speak live into answer box (max 3 min/clip)"
                                                        : "Speak your answer (up to 3 min/clip — stop anytime to edit before sending)"
                                                }
                                                className="inline-flex items-center justify-center gap-1.5 min-h-[38px] px-3.5 py-2 rounded-xl border border-cyan-500/35 bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-200 text-xs font-semibold transition-colors disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
                                            >
                                                {dictation.status === "transcribing" ? (
                                                    <>
                                                        <Loader2 size={14} className="animate-spin" />
                                                        <span>Transcribing...</span>
                                                    </>
                                                ) : (
                                                    <>
                                                        <Mic size={14} />
                                                        <span>Speak Answer</span>
                                                    </>
                                                )}
                                            </button>
                                        )
                                    )}

                                    <button
                                        type="button"
                                        onClick={handleUnifiedSubmit}
                                        disabled={!canSubmitAnswer}
                                        title={
                                            dictation.status !== "idle"
                                                ? "Finish or cancel recording before sending"
                                                : codingMode
                                                    ? "Send explanation & code together (Ctrl+Enter)"
                                                    : "Send Answer (Ctrl+Enter)"
                                        }
                                        className="inline-flex items-center justify-center gap-2 min-h-[38px] px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold shadow-md shadow-blue-600/25 transition-all disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
                                    >
                                        <Send size={15} />
                                        <span>{codingMode ? "Send Code & Explanation" : "Send Answer"}</span>
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}
