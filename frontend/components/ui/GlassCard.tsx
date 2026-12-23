"use client";

import { ReactNode } from "react";

interface GlassCardProps {
    children: ReactNode;
    className?: string;
    hover?: boolean;
}

export function GlassCard({ children, className = "", hover = false }: GlassCardProps) {


    return (
        <div
            className={`
        bg-panel border border-white/[0.08] rounded-xl shadow-elev-1
        ${hover ? "transition-all duration-300 hover:bg-raised cursor-pointer" : ""}
        ${className}
      `}
        >
            {children}
        </div>
    );
}
