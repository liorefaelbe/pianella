import type { ArrangementLevel, ArrangementSummary } from "@/types/song";
import { cn } from "@/utils/cn";

interface LevelSelectorProps {
  levels: ArrangementSummary[];
  selectedLevel: ArrangementLevel;
  onSelect: (level: ArrangementLevel) => void;
}

export function LevelSelector({ levels, selectedLevel, onSelect }: LevelSelectorProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {levels.map((level) => {
        const active = level.level === selectedLevel;
        return (
          <button
            key={level.level}
            type="button"
            onClick={() => onSelect(level.level)}
            className={cn(
              "rounded-full border px-4 py-2 text-xs font-semibold uppercase tracking-[0.2em] transition",
              active
                ? "border-[#f5c46b]/30 bg-[#f5c46b]/12 text-[#fbe7b1]"
                : "border-white/10 bg-white/[0.04] text-slate-300 hover:border-white/20 hover:text-white"
            )}
          >
            {level.label.replace("Level ", "L")}
          </button>
        );
      })}
    </div>
  );
}
