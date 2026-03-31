import { buildPianoLayout } from "@/utils/music";

interface PianoKeyboardProps {
  activePitches: number[];
}

const layout = buildPianoLayout();

export function PianoKeyboard({ activePitches }: PianoKeyboardProps) {
  const active = new Set(activePitches);
  const whiteKeys = layout.filter((key) => !key.isBlack);
  const blackKeys = layout.filter((key) => key.isBlack);

  return (
    <div className="relative h-36 overflow-hidden rounded-b-[28px] border-t border-white/10 bg-[#05070f] sm:h-40">
      <div className="relative h-full">
        {whiteKeys.map((key) => {
          const isActive = active.has(key.midi);
          const isLabelKey = key.midi % 12 === 0;
          return (
            <div
              key={key.midi}
              className={`absolute bottom-0 top-0 border-r border-slate-950/80 transition ${
                isActive
                  ? "bg-gradient-to-b from-[#fef6db] via-[#fff8ea] to-[#f5d78b] shadow-[inset_0_0_30px_rgba(245,196,107,0.4)]"
                  : "bg-gradient-to-b from-white via-slate-100 to-slate-200"
              }`}
              style={{
                left: `${key.left * 100}%`,
                width: `${key.width * 100}%`,
              }}
            >
              {isLabelKey ? (
                <span className="absolute bottom-2 left-1/2 -translate-x-1/2 text-[10px] font-medium uppercase tracking-[0.18em] text-slate-500">
                  C
                </span>
              ) : null}
            </div>
          );
        })}

        {blackKeys.map((key) => {
          const isActive = active.has(key.midi);
          return (
            <div
              key={key.midi}
              className={`absolute top-0 z-20 h-[62%] rounded-b-[10px] border border-slate-900/70 transition ${
                isActive
                  ? "bg-gradient-to-b from-[#ffd98d] via-[#f5c46b] to-[#a66a15] shadow-[0_0_24px_rgba(245,196,107,0.42)]"
                  : "bg-gradient-to-b from-slate-700 via-slate-900 to-black"
              }`}
              style={{
                left: `${key.left * 100}%`,
                width: `${key.width * 100}%`,
              }}
            />
          );
        })}
      </div>
    </div>
  );
}
