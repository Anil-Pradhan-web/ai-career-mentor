import React, { useState } from "react";
import { ChevronDown } from "lucide-react";

const FAQS = [
  {
    q: "How do the Free Starter tier limits work?",
    a: "Starter is completely free with no credit card required and opens all 5 workspaces: 1 Market Intelligence search per day, 1 LinkedIn optimization per day, 1 Resume ATS scan every 5 days, 1 8-Week Roadmap every 5 days, and 1 AI Mock Interview session every 5 days.",
  },
  {
    q: "What will the upcoming Pro plan unlock?",
    a: "When launched, Pro is planned to remove the 5-day cooldown locks and raise daily limits to higher quotas across AI Mock Interviews, Resume scans, Career Roadmaps, Live Market searches, and LinkedIn strategy generations.",
  },
  {
    q: "How does the mock interview adapt to specific companies?",
    a: "You run an adaptive 6-round Realistic Mock tailored to any of 100 curated company profiles. A private evaluator scores each turn so follow-ups and hints adapt dynamically, paired with spoken Edge-TTS audio and an integrated Monaco code editor.",
  },
  {
    q: "Are Market Intelligence salaries and companies live data?",
    a: "Yes. Every Market search queries live Tavily web results, verifies hiring employers and skill coverage directly against retrieved sources, and excludes placeholder metrics when source data is unavailable.",
  },
  {
    q: "Is my resume and career data kept private?",
    a: "Yes. We do not sell, scrape, or share your resume text with external recruiters. Your parsed profile is stored only for your account to personalize your interview rounds, roadmaps, and LinkedIn strategy.",
  },
];

export default function FAQ() {
  const [openIdx, setOpenIdx] = useState<number | null>(0);

  const toggle = (idx: number) => {
    setOpenIdx(openIdx === idx ? null : idx);
  };

  return (
    <section id="faq" className="py-20 sm:py-28 px-4 sm:px-6 bg-[#0B0F19]">
      <div className="max-w-3xl mx-auto">
        <div className="text-center mb-12">
          <h2 className="font-display text-3xl sm:text-4xl font-bold text-slate-100 tracking-tight mb-3">
            Frequently Asked Questions
          </h2>
          <p className="text-sm text-slate-400">
            Clear answers on limits, live data sourcing, and interview preparation workflows.
          </p>
        </div>

        <div className="space-y-3">
          {FAQS.map((faq, i) => {
            const isOpen = openIdx === i;
            const triggerId = `faq-trigger-${i}`;
            const panelId = `faq-panel-${i}`;
            return (
              <div
                key={faq.q}
                className="rounded-xl bg-[#080C14] border border-slate-800 overflow-hidden"
              >
                <button
                  id={triggerId}
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={panelId}
                  onClick={() => toggle(i)}
                  className="w-full py-4 px-5 sm:px-6 text-left flex items-center justify-between gap-4 text-sm font-semibold text-slate-200 hover:text-white transition-colors"
                >
                  <span>{faq.q}</span>
                  <ChevronDown
                    size={16}
                    className={`text-slate-400 shrink-0 transition-transform duration-200 ${
                      isOpen ? "rotate-180 text-blue-400" : ""
                    }`}
                  />
                </button>
                {isOpen && (
                  <div
                    id={panelId}
                    role="region"
                    aria-labelledby={triggerId}
                    className="px-5 sm:px-6 pb-5 text-xs sm:text-sm text-slate-400 leading-relaxed border-t border-slate-800/60 pt-3"
                  >
                    {faq.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
