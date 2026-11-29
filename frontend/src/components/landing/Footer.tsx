import React from "react";
import { Link } from "react-router-dom";

export default function Footer() {
  const scrollTo = (href: string) => {
    const el = document.querySelector(href);
    if (el) el.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <footer className="border-t border-slate-800 bg-[#080C14]">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-6">
        <div className="flex flex-col md:flex-row items-center justify-between gap-4">
          {/* Left: Logo + System Status */}
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2 no-underline">
              <img src="/icon.svg" alt="CareerMentor.ai" className="w-5 h-5 object-contain shrink-0" />
              <span className="font-display font-semibold text-xs text-slate-200">
                CareerMentor<span className="text-blue-400">.ai</span>
              </span>
            </Link>
            <span className="text-slate-600 text-xs">·</span>
            <div className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
              <span className="text-[10px] font-medium text-emerald-400 uppercase tracking-wider">All Systems Operational</span>
            </div>
          </div>

          {/* Center: Links */}
          <div className="flex items-center gap-5 flex-wrap justify-center">
            {[
              { label: "Features", href: "#features" },
              { label: "Pricing", href: "#pricing" },
              { label: "FAQ", href: "#faq" },
            ].map((link) => (
              <a
                key={link.label}
                href={link.href}
                onClick={(e) => { e.preventDefault(); scrollTo(link.href); }}
                className="text-xs text-slate-400 hover:text-slate-200 transition-colors cursor-pointer"
              >
                {link.label}
              </a>
            ))}
          </div>

          {/* Right: Copyright + Builder */}
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span>&copy; 2026</span>
            <a
              href="https://my-portfolio-anil.vercel.app/"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-slate-400 hover:text-slate-200 transition-colors"
            >
              Built by Anil Pradhan &rarr;
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}