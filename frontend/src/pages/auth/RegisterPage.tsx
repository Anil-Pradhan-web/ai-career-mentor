import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff, ArrowRight, Mail, Lock, User, AlertCircle, CheckCircle2 } from "lucide-react";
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

const PERKS = [
  "AI-powered career intelligence",
  "Multi-agent AI analysis in under 60s",
  "Real salary data, not guesses",
  "Interview coach that actually listens",
];

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register, googleLogin } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const pwStrength = password.length === 0 ? 0 : password.length < 6 ? 1 : password.length < 10 ? 2 : 3;
  const strengthColors = ["rgba(255,255,255,0.1)", "#ef4444", "#f59e0b", "#10b981"];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name || !email || !password) return setError("Please fill in all fields.");
    if (password.length < 6) return setError("Password must be at least 6 characters.");
    setLoading(true);
    setError("");
    try {
      await register(name, email, password);
      toast.success("Account created!");
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.response?.data?.detail || err.message || "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSuccess = async (tokenResponse: any) => {
    if (!tokenResponse.access_token) return;
    setLoading(true);
    setError("");
    try {
      await googleLogin(tokenResponse.access_token);
      toast.success("Account created!");
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Google Login failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleLogin = useGoogleLogin({
    onSuccess: handleGoogleSuccess,
    onError: () => setError("Google registration failed."),
  });

  return (
    <div className="min-h-screen flex items-center justify-center relative overflow-hidden p-6 bg-[#090D16]">
      {/* Background glow */}
      <div className="absolute pointer-events-none top-[-30%] left-[-10%] w-[60vw] h-[60vw] bg-indigo-600/[0.04] blur-[80px]" />
      <div className="absolute pointer-events-none bottom-[-30%] right-[-10%] w-[60vw] h-[60vw] bg-blue-600/[0.03] blur-[80px]" />

      <div className="flex w-full max-w-4xl overflow-hidden z-10 bg-[#0F172A] border border-white/[0.08] rounded-2xl shadow-2xl shadow-black/60">
        {/* Left Panel */}
        <div className="hidden lg:flex flex-1 flex-col justify-between p-8 bg-gradient-to-b from-indigo-600/[0.04] to-transparent border-r border-white/[0.06]">
          <Link to="/" className="flex items-center gap-2.5 no-underline">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center font-bold text-white text-base">
              CM
            </div>
            <span className="font-display font-semibold text-sm text-slate-100">
              CareerMentor<span className="text-indigo-400">.ai</span>
            </span>
          </Link>

          <div className="my-auto">
            <h2 className="font-display font-bold leading-tight mb-3 text-2xl text-slate-100 tracking-tight">
              Build your unfair career <span className="bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">advantage</span>.
            </h2>
            <p className="text-slate-400 text-xs leading-relaxed mb-8">
              Join top engineers accelerating their career growth with multi-agent AI mentoring.
            </p>

            <div className="space-y-3">
              {PERKS.map((perk, i) => (
                <div key={i} className="flex items-center gap-3">
                  <div className="w-5 h-5 rounded-full bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 shrink-0">
                    <CheckCircle2 size={13} />
                  </div>
                  <span className="text-xs text-slate-300 font-medium">{perk}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="text-[11px] text-slate-500 font-mono">
            Enterprise Grade • Zero Data Leakage • 100% Private
          </div>
        </div>

        {/* Right Panel: Form */}
        <div className="flex-1 flex flex-col justify-center p-8 sm:p-10">
          <div className="max-w-sm mx-auto w-full">
            <div className="mb-7">
              <h1 className="font-display font-bold mb-1 text-2xl text-slate-100 tracking-tight">Create Account</h1>
              <p className="text-slate-400 text-xs">
                Already have an account? <Link to="/login" className="text-indigo-400 font-semibold underline underline-offset-4 hover:text-indigo-300">Sign in</Link>
              </p>
            </div>

            {error && (
              <div className="flex items-center gap-2.5 mb-5 p-3 bg-rose-500/10 border border-rose-500/20 rounded-lg text-rose-400">
                <AlertCircle size={14} className="shrink-0" />
                <span className="text-xs font-semibold">{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <AuthInput
                label="Full Name"
                icon={User}
                type="text"
                placeholder="Jane Doe"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
              <AuthInput
                label="Email Address"
                icon={Mail}
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
              <div>
                <div className="relative">
                  <AuthInput
                    label="Password"
                    icon={Lock}
                    type={showPw ? "text" : "password"}
                    placeholder="Min 6 characters"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw(!showPw)}
                    className="absolute right-3 top-[34px] bg-transparent border-none cursor-pointer text-slate-400 hover:text-slate-200 p-1"
                  >
                    {showPw ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
                {/* Strength meter */}
                {password.length > 0 && (
                  <div className="flex gap-1.5 mt-2">
                    {[1, 2, 3].map((step) => (
                      <div
                        key={step}
                        className="h-1 flex-1 rounded-full transition-all duration-300"
                        style={{
                          background: pwStrength >= step ? strengthColors[pwStrength] : "rgba(255,255,255,0.06)",
                        }}
                      />
                    ))}
                  </div>
                )}
              </div>

              <div className="pt-2">
                <AuthButton loading={loading}>
                  <span className="flex items-center justify-center gap-2">
                    Get Started <ArrowRight size={15} />
                  </span>
                </AuthButton>
              </div>
            </form>

            <div className="flex items-center gap-3 my-6">
              <div className="flex-1 h-px bg-white/[0.08]" />
              <span className="text-[10px] font-semibold text-slate-500 tracking-widest uppercase">or</span>
              <div className="flex-1 h-px bg-white/[0.08]" />
            </div>

            <button
              type="button"
              onClick={() => handleGoogleLogin()}
              className="w-full flex items-center justify-center gap-2.5 py-3 px-4 bg-slate-800/80 hover:bg-slate-800 text-slate-200 border border-white/[0.08] rounded-lg font-medium text-xs transition-colors"
            >
              <GoogleIcon /> Continue with Google
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
