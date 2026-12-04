import axios from "axios";
import { toast } from "react-hot-toast";

/**
 * Vite statically replaces `import.meta.env.*` at build time.
 * `process` does not exist in the browser runtime, so Node-style
 * `process.env.NEXT_PUBLIC_*` reads throw `ReferenceError` here.
 */
const ENV = import.meta.env;

const FALLBACK_API_URL = "http://localhost:8000";

/** Trims whitespace and trailing slashes so `${base}/path` never doubles up. */
const normalizeUrl = (value: string): string => value.trim().replace(/\/+$/, "");

/** Resolves the backend base URL: VITE_API_URL → NEXT_PUBLIC_API_URL → localhost. */
const resolveApiBaseUrl = (): string => {
    const raw = ENV.VITE_API_URL || ENV.NEXT_PUBLIC_API_URL;
    if (!raw || !raw.trim()) return FALLBACK_API_URL;
    return normalizeUrl(raw);
};

/** Fully resolved backend base URL, safe to use for axios and native fetch(). */
export const API_BASE_URL = resolveApiBaseUrl();

const client = axios.create({
    baseURL: API_BASE_URL,
    headers: { "Content-Type": "application/json" },
});

// Attach JWT token to every request if available
client.interceptors.request.use((config) => {
    const token = typeof window !== "undefined" ? localStorage.getItem("token") : null;
    if (token && token !== "null" && token !== "undefined") {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// Single-flight refresh token promise de-duplication
let activeRefreshPromise: Promise<string> | null = null;

const refreshAccessToken = async (refreshToken: string): Promise<string> => {
    if (!activeRefreshPromise) {
        activeRefreshPromise = (async () => {
            try {
                const { data } = await axios.post(
                    `${client.defaults.baseURL}/auth/refresh`,
                    { refresh_token: refreshToken }
                );
                const newToken = data.access_token;
                if (typeof window !== "undefined") {
                    localStorage.setItem("token", newToken);
                    if (data.refresh_token && data.refresh_token !== "null" && data.refresh_token !== "undefined") {
                        localStorage.setItem("refreshToken", data.refresh_token);
                    }
                    if (data.name && data.name !== "null" && data.name !== "undefined") {
                        localStorage.setItem("userName", data.name);
                    }
                }
                return newToken;
            } finally {
                activeRefreshPromise = null;
            }
        })();
    }
    return activeRefreshPromise;
};

// Global response interceptor
client.interceptors.response.use(
    (response) => response,
    async (error) => {
        const originalRequest = error.config as any;
        const method = (originalRequest?.method || "").toLowerCase();
        const status = error.response?.status;
        const isTransientColdStart =
            method === "get" &&
            originalRequest &&
            !originalRequest._coldStartRetried &&
            error.code !== "ERR_CANCELED" &&
            (!error.response || status === 502 || status === 503 || status === 504);

        if (isTransientColdStart) {
            originalRequest._coldStartRetried = true;
            await new Promise((resolve) => setTimeout(resolve, 2000));
            return client(originalRequest);
        }

        const url = originalRequest?.url || "";
        if (error.response?.status === 429) {
            const detail = error.response?.data?.detail || "Daily limit reached. Try again tomorrow.";
            toast.error(`🚫 ${detail}`, {
                duration: 6000, position: "top-center",
                style: { background: "#1e1e2e", color: "#fff", borderRadius: "10px", border: "1px solid #ef4444", maxWidth: "420px" },
            });
            error.message = detail;
        } else if (error.response?.status === 401 && !url.includes("/auth/")) {
            const originalRequest = error.config as any;
            const refreshToken = typeof window !== "undefined" ? localStorage.getItem("refreshToken") : null;

            if (refreshToken && refreshToken !== "null" && refreshToken !== "undefined" && originalRequest && !originalRequest._retry) {
                originalRequest._retry = true;
                try {
                    const newAccessToken = await refreshAccessToken(refreshToken);
                    originalRequest.headers = originalRequest.headers || {};
                    originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
                    return client(originalRequest);
                } catch {
                    if (typeof window !== "undefined") {
                        localStorage.removeItem("refreshToken");
                    }
                }
            }

            toast.error("Session expired. Please log in again.", {
                style: { background: "#333", color: "#fff" },
            });
            if (typeof window !== "undefined") {
                localStorage.removeItem("token");
                localStorage.removeItem("refreshToken");
                localStorage.removeItem("userName");
                localStorage.removeItem("userEmail");
                setTimeout(() => { window.location.href = "/login"; }, 1000);
            }
        }
        return Promise.reject(error);
    }
);

export default client;

/** Returns the base API URL for use with native fetch() SSE calls. */
export const getBaseUrl = (): string => API_BASE_URL;

/** Returns Authorization header for use with native fetch() calls. */
export const getAuthHeaders = (): Record<string, string> => {
    const token = typeof window !== "undefined" ? localStorage.getItem("token") : null;
    return token ? { Authorization: `Bearer ${token}` } : {};
};

/**
 * Resolves the WebSocket base URL with automatic TLS/SSL protocol resolution (ws:// vs wss://).
 * Seamlessly derives from VITE_WS_URL / NEXT_PUBLIC_WS_URL or the API URL, with local fallback.
 */
export const getWsBaseUrl = (): string => {
    const explicitWsUrl = ENV.VITE_WS_URL || ENV.NEXT_PUBLIC_WS_URL;
    const apiUrl = ENV.VITE_API_URL || ENV.NEXT_PUBLIC_API_URL;

    // 1. Explicit WS URL environment variable
    if (explicitWsUrl && explicitWsUrl.trim()) {
        const raw = explicitWsUrl.trim();
        const cleanHost = raw.replace(/^https?:\/\//i, "").replace(/^wss?:\/\//i, "").replace(/\/+$/, "");
        const proto = raw.startsWith("wss://") ? "wss:" : raw.startsWith("ws://") ? "ws:" : (typeof window !== "undefined" && window.location.protocol === "https:" ? "wss:" : "ws:");
        return `${proto}//${cleanHost}`;
    }

    // 2. Derive automatically from the API URL (Production Render/Vercel)
    if (apiUrl && apiUrl.trim()) {
        const raw = apiUrl.trim();
        const cleanHost = raw.replace(/^https?:\/\//i, "").replace(/^wss?:\/\//i, "").replace(/\/+$/, "");
        const proto = raw.startsWith("https://") ? "wss:" : raw.startsWith("http://") ? "ws:" : (typeof window !== "undefined" && window.location.protocol === "https:" ? "wss:" : "ws:");
        return `${proto}//${cleanHost}`;
    }

    // 3. Browser environment fallback
    if (typeof window !== "undefined") {
        const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
        if (window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1") {
            return `${proto}//localhost:8000`;
        }
        return `${proto}//${window.location.host}`;
    }

    return "ws://localhost:8000";
};