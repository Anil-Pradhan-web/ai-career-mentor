import React from "react";
import { Loader2 } from "lucide-react";

interface Props extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  variant?: "primary" | "secondary";
}

export default function AuthButton({ children, loading, variant = "primary", className = "", ...props }: Props) {
  const variantClass = variant === "primary" ? "btn-primary" : "btn-secondary";
  return (
    <button
      type="submit"
      {...props}
      aria-busy={loading}
      disabled={loading || props.disabled}
      className={`btn btn-lg w-full ${variantClass} ${className}`}
    >
      {loading ? (
        <>
          <Loader2 className="animate-spin" size={16} />
          <span className="sr-only">Processing request...</span>
        </>
      ) : (
        children
      )}
    </button>
  );
}
