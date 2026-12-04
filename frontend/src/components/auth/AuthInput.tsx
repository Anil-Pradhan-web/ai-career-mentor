import React, { useId } from "react";

interface Props extends React.InputHTMLAttributes<HTMLInputElement> {
  icon: React.ComponentType<any>;
  label: string;
}

export default function AuthInput({ icon: Icon, label, className = "", id, ...props }: Props) {
  const generatedId = useId();
  const inputId = id || generatedId;

  return (
    <div className="mb-4">
      <label
        htmlFor={inputId}
        className="block mb-1.5 ml-0.5 text-[11px] font-semibold text-slate-400 uppercase tracking-wider"
      >
        {label}
      </label>
      <div className="relative">
        <div className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none">
          <Icon size={16} />
        </div>
        <input
          {...props}
          id={inputId}
          className={`w-full py-2.5 pl-10 pr-10 rounded-xl bg-slate-900/90 border border-slate-700/80 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500/30 transition-all ${className}`}
        />
      </div>
    </div>
  );
}
