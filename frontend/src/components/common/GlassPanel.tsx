import type { PropsWithChildren, ReactNode } from "react";

import { cn } from "@/utils/cn";

interface GlassPanelProps extends PropsWithChildren {
  title?: string;
  eyebrow?: string;
  actions?: ReactNode;
  className?: string;
}

export function GlassPanel({ title, eyebrow, actions, className, children }: GlassPanelProps) {
  return (
    <section
      className={cn(
        "rounded-[28px] border border-white/12 bg-[linear-gradient(180deg,rgba(255,255,255,0.06),rgba(255,255,255,0.03))] p-5 shadow-[0_0_0_1px_rgba(148,163,184,0.06),0_26px_80px_rgba(2,6,23,0.5)] backdrop-blur-xl",
        className
      )}
    >
      {(title || eyebrow || actions) && (
        <div className="mb-5 flex items-start justify-between gap-4">
          <div className="min-w-0">
            {eyebrow ? <p className="mb-2 text-xs uppercase tracking-[0.22em] text-slate-400">{eyebrow}</p> : null}
            {title ? <h2 className="break-words font-display text-2xl font-semibold tracking-tight text-white">{title}</h2> : null}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}
