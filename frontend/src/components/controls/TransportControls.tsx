import type { SoundMode } from "@/types/song";
import { formatTime } from "@/utils/format";

interface TransportControlsProps {
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  speed: number;
  volume: number;
  soundMode: SoundMode;
  sampleState: "loading" | "ready" | "error";
  sampleError?: string | null;
  hasSourceAudio: boolean;
  isFullscreen: boolean;
  onTogglePlayback: () => Promise<void>;
  onRestart: () => void;
  onSpeedChange: (value: number) => void;
  onVolumeChange: (value: number) => void;
  onSoundModeChange: (value: SoundMode) => void;
  onToggleFullscreen: () => Promise<void> | void;
}

const SPEED_OPTIONS = [0.5, 0.75, 1, 1.25];
const SOUND_MODE_LABELS: Record<SoundMode, string> = {
  song: "Song",
  blend: "Blend",
  piano: "Piano",
};

export function TransportControls({
  isPlaying,
  currentTime,
  duration,
  speed,
  volume,
  soundMode,
  sampleState,
  sampleError,
  hasSourceAudio,
  isFullscreen,
  onTogglePlayback,
  onRestart,
  onSpeedChange,
  onVolumeChange,
  onSoundModeChange,
  onToggleFullscreen,
}: TransportControlsProps) {
  const sampleStatusLabel =
    sampleState === "ready"
      ? "Sampled piano ready"
      : sampleState === "loading"
        ? "Loading piano samples"
        : "Piano samples unavailable";

  return (
    <div className="rounded-[24px] border border-white/10 bg-[linear-gradient(180deg,rgba(8,13,29,0.9),rgba(5,8,18,0.84))] p-3 shadow-[0_18px_60px_rgba(0,0,0,0.24)]">
      <div className="flex flex-col gap-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => void onTogglePlayback()}
              disabled={sampleState === "loading" && !hasSourceAudio}
              className="inline-flex h-10 items-center justify-center rounded-full bg-[linear-gradient(90deg,#fff0bf,#f5c46b,#e6a23c)] px-5 text-xs font-semibold uppercase tracking-[0.18em] text-slate-950 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-70"
            >
              {sampleState === "loading" && !hasSourceAudio ? "Loading Piano..." : isPlaying ? "Pause" : "Play"}
            </button>

            <button
              type="button"
              onClick={onRestart}
              className="inline-flex h-10 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] px-5 text-xs font-semibold uppercase tracking-[0.18em] text-white transition hover:border-white/20 hover:bg-white/[0.08]"
            >
              Restart
            </button>

            <button
              type="button"
              onClick={() => void onToggleFullscreen()}
              className="inline-flex h-10 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] px-5 text-xs font-semibold uppercase tracking-[0.18em] text-white transition hover:border-white/20 hover:bg-white/[0.08]"
            >
              {isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
            </button>

            <div className="rounded-full border border-white/10 bg-white/[0.04] px-4 py-2.5 text-xs font-semibold uppercase tracking-[0.18em] text-slate-200">
              {formatTime(currentTime)} / {formatTime(duration)}
            </div>
          </div>

          <div className="rounded-full border border-white/10 bg-white/[0.03] px-4 py-2 text-xs font-medium uppercase tracking-[0.22em] text-slate-400">
            {sampleStatusLabel}
          </div>
        </div>

        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:gap-5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs uppercase tracking-[0.24em] text-slate-500">Speed</span>
              <div className="flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.03] p-1">
                {SPEED_OPTIONS.map((option) => (
                  <button
                    key={option}
                    type="button"
                    onClick={() => onSpeedChange(option)}
                    className={`rounded-full px-3 py-2 text-xs font-semibold uppercase tracking-[0.18em] transition ${
                      speed === option ? "bg-white text-slate-950" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {option * 100}%
                  </button>
                ))}
              </div>
            </div>

            <div className="flex min-w-[220px] items-center gap-3 rounded-full border border-white/10 bg-white/[0.03] px-4 py-2.5">
              <span className="text-xs uppercase tracking-[0.24em] text-slate-500">Volume</span>
              <input
                type="range"
                min={0}
                max={100}
                step={1}
                value={Math.round(volume * 100)}
                onChange={(event) => onVolumeChange(Number(event.target.value) / 100)}
                className="h-1.5 flex-1 cursor-pointer appearance-none rounded-full bg-white/15 accent-[#f5c46b]"
                aria-label="Lesson volume"
              />
              <span className="w-10 text-right text-xs font-semibold uppercase tracking-[0.14em] text-slate-200">
                {Math.round(volume * 100)}%
              </span>
            </div>
          </div>

          {hasSourceAudio ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs uppercase tracking-[0.24em] text-slate-500">Sound</span>
              <div className="flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.03] p-1">
                {(["piano", "blend", "song"] as SoundMode[]).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => onSoundModeChange(mode)}
                    className={`rounded-full px-3 py-2 text-xs font-semibold uppercase tracking-[0.18em] transition ${
                      soundMode === mode ? "bg-[#f5c46b] text-slate-950" : "text-slate-400 hover:text-white"
                    }`}
                  >
                    {SOUND_MODE_LABELS[mode]}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </div>

        {sampleError ? <div className="text-sm text-rose-200">{sampleError}</div> : null}
      </div>
    </div>
  );
}
