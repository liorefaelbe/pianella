import type { ProcessingState } from "@/types/song";
import { cn } from "@/utils/cn";

interface StatusBadgeProps {
  state: ProcessingState;
}

const STATUS_STYLES: Record<ProcessingState, string> = {
  processing: "border-cyan-400/30 bg-cyan-400/10 text-cyan-100",
  completed: "border-emerald-400/30 bg-emerald-400/10 text-emerald-100",
  failed: "border-rose-400/30 bg-rose-400/10 text-rose-100",
};

export function StatusBadge({ state }: StatusBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-3 py-1 text-xs font-medium uppercase tracking-[0.18em]",
        STATUS_STYLES[state]
      )}
    >
      {state}
    </span>
  );
}
