import type { SongSectionMarker } from "@/types/song";
import { formatTime } from "@/utils/format";

interface ProgressTimelineProps {
  currentTime: number;
  duration: number;
  markers: SongSectionMarker[];
  onSeek: (time: number) => void;
}

export function ProgressTimeline({ currentTime, duration, markers, onSeek }: ProgressTimelineProps) {
  return (
    <div className="rounded-[20px] border border-white/10 bg-slate-950/45 px-3 py-2.5">
      <div className="mb-2 flex items-center justify-between text-[11px] uppercase tracking-[0.18em] text-slate-500">
        <span>{formatTime(currentTime)}</span>
        <span>{formatTime(duration)}</span>
      </div>

      <div className="relative">
        <input
          type="range"
          min={0}
          max={duration || 0}
          step={0.01}
          value={currentTime}
          onChange={(event) => onSeek(Number(event.target.value))}
          className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-white/10 accent-[#f5c46b]"
        />

        <div className="pointer-events-none absolute inset-x-0 top-1/2 -translate-y-1/2">
          {markers.map((marker) => (
            <div
              key={`${marker.label}-${marker.startSeconds}`}
              className="absolute h-3 w-0.5 rounded-full"
              style={{
                left: duration ? `${(marker.startSeconds / duration) * 100}%` : "0%",
                backgroundColor: marker.color,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
