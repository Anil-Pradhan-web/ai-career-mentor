import { useState, useRef, useCallback, useEffect } from "react";
import { transcribeInterviewAudio } from "@/services/interview";

export type DictationEngine = "cloud" | "browser";
export type DictationStatus = "idle" | "recording" | "transcribing";

export const MAX_RECORDING_SECONDS = 180;
export const WARNING_RECORDING_SECONDS = 150;
const MIN_VALID_CLIP_MS = 1200;

interface UseVoiceDictationOptions {
    role?: string;
    company?: string;
    disabled?: boolean;
    onBeforeStart?: () => void;
    onTranscript: (text: string) => void;
}

interface BrowserSpeechRecognitionEvent {
    resultIndex: number;
    results: ArrayLike<{
        isFinal: boolean;
        0: { transcript: string };
    }>;
}

interface BrowserSpeechRecognition {
    continuous: boolean;
    interimResults: boolean;
    lang: string;
    onresult: ((event: BrowserSpeechRecognitionEvent) => void) | null;
    onerror: ((event: { error?: string }) => void) | null;
    onend: (() => void) | null;
    start: () => void;
    stop: () => void;
    abort: () => void;
}

function getSpeechRecognitionCtor(): (new () => BrowserSpeechRecognition) | null {
    if (typeof window === "undefined") return null;
    const w = window as unknown as {
        SpeechRecognition?: new () => BrowserSpeechRecognition;
        webkitSpeechRecognition?: new () => BrowserSpeechRecognition;
    };
    return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export function getSupportedAudioMimeType(): string {
    if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
        return "";
    }
    const candidates = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/ogg;codecs=opus",
        "audio/mp4;codecs=mp4a.40.2",
        "audio/mp4",
        "audio/aac",
    ];
    for (const mime of candidates) {
        if (MediaRecorder.isTypeSupported(mime)) {
            return mime;
        }
    }
    return "";
}

function getExtensionForMime(mimeType: string): string {
    const low = (mimeType || "").toLowerCase();
    if (low.includes("mp4") || low.includes("aac")) return "mp4";
    if (low.includes("ogg")) return "ogg";
    if (low.includes("wav")) return "wav";
    return "webm";
}

function deduplicateSpeechFragment(text: string): string {
    return text
        .replace(/\b(\w+)(?:\s+\1\b)+/gi, "$1")
        .replace(/\s+/g, " ")
        .trim();
}

function mapMediaErrorMessage(err: unknown): string {
    const e = err as { name?: string; message?: string };
    const name = e?.name || "";
    if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        return "Microphone permission denied. Enable mic access in browser settings or type your answer.";
    }
    if (name === "NotFoundError" || name === "DevicesNotFoundError") {
        return "No microphone found on this device. Connect a mic or type your answer.";
    }
    if (name === "NotReadableError" || name === "TrackStartError") {
        return "Microphone is busy in another app or tab. Close other audio apps and try again.";
    }
    if (typeof window !== "undefined" && !window.isSecureContext) {
        return "Microphone requires HTTPS (or localhost) to record audio.";
    }
    return e?.message || "Unable to access microphone. You can still type your response directly.";
}

export function useVoiceDictation({
    role,
    company,
    disabled = false,
    onBeforeStart,
    onTranscript,
}: UseVoiceDictationOptions) {
    const isCloudRecordingSupported =
        typeof window !== "undefined" &&
        typeof navigator !== "undefined" &&
        Boolean(navigator.mediaDevices?.getUserMedia) &&
        typeof MediaRecorder !== "undefined";

    const isBrowserSpeechSupported = Boolean(getSpeechRecognitionCtor());

    const [engine, setEngine] = useState<DictationEngine>("cloud");
    const [status, setStatus] = useState<DictationStatus>("idle");
    const [elapsedSeconds, setElapsedSeconds] = useState(0);
    const [audioLevel, setAudioLevel] = useState(0);
    const [interimText, setInterimText] = useState("");
    const [errorMessage, setErrorMessage] = useState<string | null>(null);
    const [remainingDailyClips, setRemainingDailyClips] = useState<number | null>(null);

    const recorderRef = useRef<MediaRecorder | null>(null);
    const streamRef = useRef<MediaStream | null>(null);
    const chunksRef = useRef<Blob[]>([]);
    const startedAtRef = useRef<number>(0);
    const stopActionRef = useRef<"transcribe" | "cancel">("transcribe");
    const timerIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const audioCtxRef = useRef<AudioContext | null>(null);
    const meterIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
    const uploadAbortRef = useRef<AbortController | null>(null);

    const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
    const wantsListeningRef = useRef(false);

    const onTranscriptRef = useRef(onTranscript);
    onTranscriptRef.current = onTranscript;
    const onBeforeStartRef = useRef(onBeforeStart);
    onBeforeStartRef.current = onBeforeStart;
    const roleRef = useRef(role);
    roleRef.current = role;
    const companyRef = useRef(company);
    companyRef.current = company;

    const releaseMediaResources = useCallback(() => {
        if (timerIntervalRef.current) {
            clearInterval(timerIntervalRef.current);
            timerIntervalRef.current = null;
        }
        if (meterIntervalRef.current) {
            clearInterval(meterIntervalRef.current);
            meterIntervalRef.current = null;
        }
        if (audioCtxRef.current) {
            audioCtxRef.current.close().catch(() => {});
            audioCtxRef.current = null;
        }
        if (streamRef.current) {
            streamRef.current.getTracks().forEach((track) => {
                try {
                    track.stop();
                } catch {
                    // ignore track teardown errors
                }
            });
            streamRef.current = null;
        }
        setAudioLevel(0);
    }, []);

    const stopBrowserSpeechInternal = useCallback((abortImmediately = false) => {
        wantsListeningRef.current = false;
        if (timerIntervalRef.current) {
            clearInterval(timerIntervalRef.current);
            timerIntervalRef.current = null;
        }
        if (recognitionRef.current) {
            recognitionRef.current.onresult = null;
            recognitionRef.current.onerror = null;
            recognitionRef.current.onend = null;
            try {
                if (abortImmediately) {
                    recognitionRef.current.abort();
                } else {
                    recognitionRef.current.stop();
                }
            } catch {
                // ignore stop errors on already-ended session
            }
            recognitionRef.current = null;
        }
        setInterimText("");
        setElapsedSeconds(0);
        setStatus("idle");
    }, []);

    const cancelRecording = useCallback(() => {
        if (uploadAbortRef.current) {
            uploadAbortRef.current.abort();
            uploadAbortRef.current = null;
        }
        if (wantsListeningRef.current || recognitionRef.current) {
            stopBrowserSpeechInternal(true);
            return;
        }
        stopActionRef.current = "cancel";
        if (recorderRef.current && recorderRef.current.state !== "inactive") {
            try {
                recorderRef.current.stop();
            } catch {
                releaseMediaResources();
                setElapsedSeconds(0);
                setStatus("idle");
            }
        } else {
            releaseMediaResources();
            setElapsedSeconds(0);
            setStatus("idle");
        }
    }, [releaseMediaResources, stopBrowserSpeechInternal]);

    const stopRecording = useCallback(() => {
        if (wantsListeningRef.current || recognitionRef.current) {
            stopBrowserSpeechInternal(false);
            return;
        }
        stopActionRef.current = "transcribe";
        if (recorderRef.current && recorderRef.current.state !== "inactive") {
            try {
                recorderRef.current.stop();
            } catch {
                releaseMediaResources();
                setStatus("idle");
            }
        }
    }, [releaseMediaResources, stopBrowserSpeechInternal]);

    const startElapsedTimer = useCallback((onMaxReached: () => void) => {
        startedAtRef.current = Date.now();
        setElapsedSeconds(0);
        if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
        timerIntervalRef.current = setInterval(() => {
            const secs = Math.floor((Date.now() - startedAtRef.current) / 1000);
            setElapsedSeconds(secs);
            if (secs >= MAX_RECORDING_SECONDS) {
                onMaxReached();
            }
        }, 500);
    }, []);

    const startBrowserDictation = useCallback(() => {
        const Ctor = getSpeechRecognitionCtor();
        if (!Ctor) {
            setErrorMessage("Live browser dictation isn't supported here. Switched to AI Mic.");
            setEngine("cloud");
            return;
        }

        setErrorMessage(null);
        setInterimText("");
        onBeforeStartRef.current?.();

        const recognition = new Ctor();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = "en-IN";
        recognitionRef.current = recognition;
        wantsListeningRef.current = true;
        setStatus("recording");

        startElapsedTimer(() => stopBrowserSpeechInternal(false));

        recognition.onresult = (event: BrowserSpeechRecognitionEvent) => {
            let interim = "";
            let finalSegment = "";
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const item = event.results[i];
                const transcript = item[0]?.transcript || "";
                if (item.isFinal) {
                    finalSegment += (finalSegment ? " " : "") + transcript;
                } else {
                    interim += transcript;
                }
            }
            const cleanedFinal = deduplicateSpeechFragment(finalSegment);
            if (cleanedFinal) {
                onTranscriptRef.current(cleanedFinal);
            }
            setInterimText(deduplicateSpeechFragment(interim));
        };

        recognition.onerror = (event: { error?: string }) => {
            const errCode = event?.error || "";
            if (errCode === "aborted" || errCode === "no-speech") {
                return;
            }
            if (errCode === "network") {
                stopBrowserSpeechInternal(true);
                setEngine("cloud");
                setErrorMessage("Live browser speech is blocked in this browser (common on Brave). Switched to AI Mic.");
                return;
            }
            if (errCode === "not-allowed" || errCode === "audio-capture") {
                stopBrowserSpeechInternal(true);
                setErrorMessage("Microphone permission denied or unavailable.");
            }
        };

        recognition.onend = () => {
            if (!wantsListeningRef.current) {
                return;
            }
            const elapsedSecs = Math.floor((Date.now() - startedAtRef.current) / 1000);
            if (elapsedSecs >= MAX_RECORDING_SECONDS) {
                stopBrowserSpeechInternal(false);
                return;
            }
            try {
                recognition.start();
            } catch {
                stopBrowserSpeechInternal(false);
            }
        };

        try {
            recognition.start();
        } catch (err) {
            stopBrowserSpeechInternal(true);
            setErrorMessage(mapMediaErrorMessage(err));
        }
    }, [startElapsedTimer, stopBrowserSpeechInternal]);

    const startCloudRecording = useCallback(async () => {
        if (!isCloudRecordingSupported) {
            setErrorMessage("Audio recording isn't supported in this browser. Please type your response.");
            return;
        }

        setErrorMessage(null);
        setInterimText("");
        onBeforeStartRef.current?.();

        let stream: MediaStream;
        try {
            stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true,
                },
            });
        } catch (err) {
            setErrorMessage(mapMediaErrorMessage(err));
            return;
        }

        streamRef.current = stream;
        chunksRef.current = [];
        stopActionRef.current = "transcribe";

        // Setup live RMS volume meter using the same single mic stream
        try {
            const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
            if (AudioCtx) {
                const ctx = new AudioCtx();
                const source = ctx.createMediaStreamSource(stream);
                const analyser = ctx.createAnalyser();
                analyser.fftSize = 256;
                source.connect(analyser);
                audioCtxRef.current = ctx;
                const dataArray = new Uint8Array(analyser.frequencyBinCount);
                meterIntervalRef.current = setInterval(() => {
                    analyser.getByteTimeDomainData(dataArray);
                    let sumSq = 0;
                    for (let i = 0; i < dataArray.length; i++) {
                        const normalized = (dataArray[i] - 128) / 128;
                        sumSq += normalized * normalized;
                    }
                    const rms = Math.sqrt(sumSq / dataArray.length);
                    setAudioLevel(Math.min(1, rms * 3.5));
                }, 80);
            }
        } catch {
            // Audio visualizer is optional enhancement; ignore if Web Audio unavailable
        }

        const preferredMime = getSupportedAudioMimeType();
        let recorder: MediaRecorder;
        try {
            recorder = preferredMime ? new MediaRecorder(stream, { mimeType: preferredMime }) : new MediaRecorder(stream);
        } catch {
            recorder = new MediaRecorder(stream);
        }
        recorderRef.current = recorder;

        recorder.ondataavailable = (event: BlobEvent) => {
            if (event.data && event.data.size > 0) {
                chunksRef.current.push(event.data);
            }
        };

        recorder.onerror = () => {
            releaseMediaResources();
            recorderRef.current = null;
            setStatus("idle");
            setElapsedSeconds(0);
            setErrorMessage("Recording interrupted. Please try speaking again or type your answer.");
        };

        recorder.onstop = async () => {
            const durationMs = Date.now() - startedAtRef.current;
            const action = stopActionRef.current;
            const actualMime = recorder.mimeType || preferredMime || "audio/webm";
            const recordedChunks = chunksRef.current;
            chunksRef.current = [];
            recorderRef.current = null;
            releaseMediaResources();
            setElapsedSeconds(0);

            if (action === "cancel") {
                setStatus("idle");
                return;
            }

            if (durationMs < MIN_VALID_CLIP_MS) {
                setStatus("idle");
                setErrorMessage("Hold/speak for at least 1.5 seconds before stopping.");
                return;
            }

            const audioBlob = new Blob(recordedChunks, { type: actualMime });
            if (audioBlob.size < 256) {
                setStatus("idle");
                setErrorMessage("No audio captured. Check that your microphone isn't muted.");
                return;
            }

            setStatus("transcribing");
            const controller = new AbortController();
            uploadAbortRef.current = controller;

            try {
                const ext = getExtensionForMime(actualMime);
                const result = await transcribeInterviewAudio(audioBlob, ext, {
                    role: roleRef.current,
                    company: companyRef.current,
                    signal: controller.signal,
                });

                if (typeof result.remaining_daily_clips === "number") {
                    setRemainingDailyClips(result.remaining_daily_clips);
                }

                const cleanText = (result.text || "").trim();
                if (!cleanText) {
                    setErrorMessage("Didn't catch any clear speech — speak closer to your mic or try again.");
                } else {
                    onTranscriptRef.current(cleanText);
                }
            } catch (err) {
                const ax = err as {
                    name?: string;
                    code?: string;
                    response?: { status?: number; data?: { detail?: string } };
                    message?: string;
                };
                if (ax?.name === "CanceledError" || ax?.code === "ERR_CANCELED") {
                    return;
                }
                const detail = ax?.response?.data?.detail;
                if (ax?.response?.status === 429) {
                    setErrorMessage(detail || "Daily voice dictation limit reached. Please type or switch to Live Browser.");
                } else if (ax?.response?.status === 503) {
                    setErrorMessage(detail || "Voice servers are busy right now. Please type or try Live Browser.");
                } else {
                    setErrorMessage(detail || ax?.message || "Failed to transcribe audio. Please try again.");
                }
            } finally {
                uploadAbortRef.current = null;
                setStatus("idle");
            }
        };

        // Hardware unplug / permission revoke guard
        const [audioTrack] = stream.getAudioTracks();
        if (audioTrack) {
            audioTrack.onended = () => {
                if (recorderRef.current && recorderRef.current.state === "recording") {
                    stopRecording();
                }
            };
        }

        setStatus("recording");
        startElapsedTimer(() => stopRecording());
        // 1000ms timeslice ensures valid MP4 container atoms on iOS/macOS Safari
        recorder.start(1000);
    }, [isCloudRecordingSupported, releaseMediaResources, startElapsedTimer, stopRecording]);

    const startRecording = useCallback(() => {
        if (disabled || status !== "idle") return;
        if (engine === "browser") {
            startBrowserDictation();
        } else {
            void startCloudRecording();
        }
    }, [disabled, engine, startBrowserDictation, startCloudRecording, status]);

    const switchEngine = useCallback(
        (nextEngine: DictationEngine) => {
            if (nextEngine === engine) return;
            if (status !== "idle") {
                cancelRecording();
            }
            setErrorMessage(null);
            setEngine(nextEngine);
        },
        [cancelRecording, engine, status]
    );

    const clearError = useCallback(() => setErrorMessage(null), []);

    // Automatically clean up mic / active upload when disabled (e.g. turn blocked or interview ends) or unmounted
    useEffect(() => {
        if (disabled && status !== "idle") {
            cancelRecording();
        }
    }, [cancelRecording, disabled, status]);

    useEffect(() => {
        return () => {
            if (uploadAbortRef.current) {
                uploadAbortRef.current.abort();
                uploadAbortRef.current = null;
            }
            if (wantsListeningRef.current || recognitionRef.current) {
                stopBrowserSpeechInternal(true);
            }
            if (recorderRef.current && recorderRef.current.state !== "inactive") {
                stopActionRef.current = "cancel";
                try {
                    recorderRef.current.stop();
                } catch {
                    // ignore
                }
            }
            releaseMediaResources();
        };
    }, [releaseMediaResources, stopBrowserSpeechInternal]);

    return {
        engine,
        status,
        elapsedSeconds,
        audioLevel,
        interimText,
        errorMessage,
        remainingDailyClips,
        isCloudRecordingSupported,
        isBrowserSpeechSupported,
        isNearLimit: status === "recording" && elapsedSeconds >= WARNING_RECORDING_SECONDS,
        startRecording,
        stopRecording,
        cancelRecording,
        switchEngine,
        clearError,
    };
}
