import React from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const COMPANIES = [
  { name: "Google", logo: "/google.svg", height: "h-5 sm:h-6" },
  { name: "Microsoft", logo: "/microsoft.svg", height: "h-4 sm:h-5" },
  { name: "Amazon", logo: "/amazon.svg", height: "h-5 sm:h-6" },
  { name: "Meta", logo: "/meta.svg", height: "h-4 sm:h-5" },
  { name: "NVIDIA", logo: "/nvidia.svg", height: "h-4 sm:h-5" },
  { name: "Apple", logo: "/apple.svg", height: "h-5 sm:h-6" },
  { name: "Netflix", logo: "/netflix.svg", height: "h-4 sm:h-5" },
  { name: "OpenAI", logo: "/openai.svg", height: "h-4 sm:h-5" },
];

export default function Hero() {
  const { isAuthenticated } = useAuth();

  const scrollToFeatures = (e: React.MouseEvent<HTMLAnchorElement>) => {
    e.preventDefault();
    document.querySelector("#features")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <section className="relative pt-32 pb-12 sm:pt-36 sm:pb-16 overflow-hidden bg-[#080C14]">
      {/* Subtle top ambient light */}
      <div
        className="absolute top-0 left-1/2 -translate-x-1/2 w-[760px] h-[340px] pointer-events-none"
        style={{
          background:
            "radial-gradient(ellipse 680px 320px at 50% 0%, rgba(59, 130, 246, 0.11), transparent 72%)",
          filter: "blur(36px)",
        }}
      />

      <div className="max-w-5xl mx-auto px-4 sm:px-6 relative z-10 text-center">
        <h1 className="font-display text-4xl sm:text-5xl md:text-[3.35rem] font-bold tracking-tight leading-[1.1] text-slate-50 max-w-3xl mx-auto">
          AI Career Preparation <br className="hidden sm:inline" />
          Across Every Tech Role
        </h1>

        <p className="mt-5 text-base sm:text-[17px] text-slate-400 max-w-xl mx-auto leading-relaxed font-normal">
          From software and AI to cloud, cybersecurity, and game dev—audit your resume, practice realistic interviews, and follow a live market roadmap.
        </p>

        {/* Actions */}
        <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3.5">
          <Link
            to={isAuthenticated ? "/dashboard" : "/register"}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-semibold text-sm text-white bg-blue-600 hover:bg-blue-500 transition-colors shadow-lg shadow-blue-600/20 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/70"
          >
            <span>{isAuthenticated ? "Open Dashboard" : "Get Started Free"}</span>
            <ArrowRight size={15} />
          </Link>

          <a
            href="#features"
            onClick={scrollToFeatures}
            className="w-full sm:w-auto inline-flex items-center justify-center px-6 py-3 rounded-xl font-medium text-sm text-slate-200 hover:text-white bg-white/[0.04] hover:bg-white/[0.08] border border-white/[0.1] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-400/60"
          >
            Explore features
          </a>
        </div>

        {/* Company Hiring-Standards Strip */}
        <div className="mt-16 pt-8 border-t border-white/[0.06]">
          <p className="text-xs font-medium text-slate-400 mb-6">
            Calibrated for interview standards across leading engineering teams
          </p>

          <div className="flex flex-wrap items-center justify-center gap-7 sm:gap-10">
            {COMPANIES.map((company) => (
              <div
                key={company.name}
                className="flex items-center justify-center px-1.5 py-0.5 transition-all duration-200 opacity-80 hover:opacity-100 hover:scale-105"
                title={company.name}
              >
                <img
                  src={company.logo}
                  alt={`${company.name} logo`}
                  className={`${company.height} w-auto max-w-[120px] object-contain`}
                />
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
