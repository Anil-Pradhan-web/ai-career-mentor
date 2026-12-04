import React, { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Eye, EyeOff, ArrowRight, Mail, Lock, AlertCircle, Shield, Loader2 } from "lucide-react";
import { toast } from "react-hot-toast";
import { useGoogleLogin } from "@react-oauth/google";
import AuthInput from "@/components/auth/AuthInput";
import AuthButton from "@/components/auth/AuthButton";
import { useAuth } from "@/context/AuthContext";

const GoogleIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
    <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4" />
    <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853" />
    <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z" fill="#FBBC05" />
    <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335" />
  </svg>
);

export default function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, googleLogin, isAuthenticated } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [error, setError] = useState("");

  const redirectTo = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || "/dashboard";

  const handleGoogleSuccess = async (tokenResponse: any) => {
    if (!tokenResponse.access_token) return;
    setGoogleLoading(true);
    setError("");
    try {
      await googleLogin(tokenResponse.access_token);
      toast.success("Welcome back!");
      navigate(redirectTo, { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.detail || "Google Login failed.");
    } finally {
      setGoogleLoading(false);
    }
  };

  const handleGoogleLogin = useGoogleLogin({
    onSuccess: handleGoogleSuccess,
    onError: () => setError("Google login failed."),
  });

  if (isAuthenticated) {
    return <Navigate to={redirectTo} replace />;
  }

  const isBusy = loading || googleLoading;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password.trim()) return setError("Please fill in all fields.");
    setLoading(true);
    setError("");
    try {
      await login(trimmedEmail, password);
      toast.success("Welcome back!");
      navigate(redirectTo, { replace: true });
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || "Invalid credentials.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center relative overflow-hidden p-6 bg-[#090D16]">
      {/* Background glow */}
      <div className="absolute pointer-events-none top-[-30%] left-[-10%] w-[60vw] h-[60vw] bg-blue-600/[0.04] blur-[80px]" />
      <div className="absolute pointer-events-none bottom-[-30%] right-[-10%] w-[60vw] h-[60vw] bg-purple-600/[0.03] blur-[80px]" />

      <div className="flex w-full max-w-4xl overflow-hidden z-10 bg-[#0F172A] border border-white/[0.08] rounded-2xl shadow-2xl shadow-black/60">
        {/* Left Panel */}
        <div className="hidden lg:flex flex-1 flex-col justify-between p-8 bg-gradient-to-b from-blue-600/[0.04] to-transparent border-r border-white/[0.06]">
          <Link to="/" className="flex items-center gap-2.5 no-underline">
            <img src="/icon.svg" alt="CareerMentor.ai" className="w-8 h-8 rounded-lg object-contain" />
            <span className="font-display font-semibold text-sm text-slate-100">
              CareerMentor<span className="text-blue-500">.ai</span>
            </span>
          </Link>

          <div className="mt-auto">
            <h2 className="font-display font-bold leading-tight mb-3 text-2xl text-slate-100 tracking-tight">
              Welcome back to your <span className="bg-gradient-to-r from-blue-400 to-indigo-400 bg-clip-text text-transparent">Command Center</span>.
            </h2>
            <p className="text-slate-400 text-xs leading-relaxed mb-8">
              Pick up right where you left off. Review your latest mock interview, update your roadmap, and track your placements.
            </p>
            <div className="flex items-center gap-3 p-3 bg-slate-900/60 border border-white/[0.06] rounded-xl">
              <div className="flex items-center justify-center shrink-0 w-9 h-9 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400">
                <Shield size={16} />
              </div>
              <div>
                <div className="text-xs font-semibold text-slate-200">Private Career Workspace</div>
                <div className="text-[11px] text-slate-400">Encrypted session &amp; personal history</div>
              </div>
            </div>
          </div>
        </div>

        {/* Right Panel: Form */}
        <div className="flex-1 flex flex-col justify-center p-8 sm:p-10">
          <div className="max-w-sm mx-auto w-full">
            <div className="mb-7">
              <h1 className="font-display font-bold mb-1 text-2xl text-slate-100 tracking-tight">Sign In</h1>
              <p className="text-slate-400 text-xs">
                New here? <Link to="/register" className="text-blue-400 font-semibold underline underline-offset-4 hover:text-blue-300">Create account</Link>
              </p>
            </div>

            {error && (
              <div role="alert" aria-live="polite" className="flex items-center gap-2.5 mb-5 p-3 bg-rose-500/10 border border-rose-500/20 rounded-lg text-rose-400">
                <AlertCircle size={14} className="shrink-0" />
                <span className="text-xs font-semibold">{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <AuthInput
                label="Email Address"
                icon={Mail}
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
              <div className="relative">
                <AuthInput
                  label="Password"
                  icon={Lock}
                  type={showPw ? "text" : "password"}
                  autoComplete="current-password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button
                  type="button"
                  aria-label={showPw ? "Hide password" : "Show password"}
                  aria-pressed={showPw}
                  onClick={() => setShowPw(!showPw)}
                  className="absolute right-3 top-[34px] bg-transparent border-none cursor-pointer text-slate-400 hover:text-slate-200 p-1"
                >
                  {showPw ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
              <div className="pt-2">
                <AuthButton loading={loading} disabled={isBusy}>
                  <span className="flex items-center justify-center gap-2">
                    Sign In <ArrowRight size={15} />
                  </span>
                </AuthButton>
              </div>
            </form>

            <div className="flex items-center gap-3 my-6">
              <div className="flex-1 h-px bg-white/[0.08]" />
              <span className="text-[10px] font-semibold text-slate-400 tracking-widest uppercase">or</span>
              <div className="flex-1 h-px bg-white/[0.08]" />
            </div>

            <button
              type="button"
              disabled={isBusy}
              aria-busy={googleLoading}
              onClick={() => handleGoogleLogin()}
              className="w-full flex items-center justify-center gap-2.5 py-3 px-4 bg-slate-800/80 hover:bg-slate-800 text-slate-200 border border-white/[0.08] rounded-lg font-medium text-xs transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {googleLoading ? <Loader2 className="animate-spin" size={16} /> : <GoogleIcon />}
              <span>{googleLoading ? "Signing in with Google..." : "Continue with Google"}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
