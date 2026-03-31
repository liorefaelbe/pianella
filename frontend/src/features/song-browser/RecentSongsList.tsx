import { Link } from "react-router-dom";

import { GlassPanel } from "@/components/common/GlassPanel";
import { StatusBadge } from "@/components/common/StatusBadge";
import type { SongSummary } from "@/types/song";
import { formatRelativeDate, formatTime } from "@/utils/format";

interface RecentSongsListProps {
  songs: SongSummary[];
  isLoading: boolean;
  error: string | null;
  onDeleteSong: (songId: string) => Promise<void>;
  className?: string;
  compact?: boolean;
}

export function RecentSongsList({
  songs,
  isLoading,
  error,
  onDeleteSong,
  className,
  compact = false,
}: RecentSongsListProps) {
  return (
    <GlassPanel eyebrow="Library" title="Your Lessons" className={className}>
      {isLoading ? <p className="text-sm text-slate-400">Loading lessons...</p> : null}
      {error ? (
        <div className="rounded-2xl border border-rose-400/25 bg-rose-400/10 px-4 py-3 text-sm text-rose-100">{error}</div>
      ) : null}
      {!isLoading && !error && songs.length === 0 ? <p className="text-sm text-slate-400">No lessons yet.</p> : null}

      <div className={`scrollbar-thin mt-5 space-y-3 overflow-y-auto pr-1 ${compact ? "max-h-[calc(100vh-170px)]" : "max-h-[320px]"}`}>
        {songs.map((song) => {
          const targetPath =
            song.status.state === "completed" ? `/songs/${song.songId}` : `/songs/${song.songId}/processing`;
          const statusLabel = song.status.state === "completed" ? "Ready" : song.status.message;

          return (
            <div
              key={song.songId}
              className={`rounded-[22px] border border-white/10 bg-[linear-gradient(180deg,rgba(8,13,29,0.82),rgba(6,9,20,0.68))] ${compact ? "p-4" : "p-4"}`}
            >
              <Link to={targetPath} className="block min-w-0">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <h3
                      className={`break-words font-display font-semibold leading-tight text-white transition hover:text-cyan-100 ${compact ? "text-[1.08rem]" : "text-lg"}`}
                    >
                      {song.title}
                    </h3>
                    <p className={`mt-1 break-words text-slate-400 ${compact ? "text-[13px]" : "text-sm"}`}>{song.artistName}</p>
                  </div>
                  <StatusBadge state={song.status.state} />
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  {[song.sourceLabel, formatTime(song.durationSeconds), formatRelativeDate(song.updatedAt)].map((item) => (
                    <span
                      key={`${song.songId}-${item}`}
                      className={`rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-1 text-[10px] font-medium uppercase tracking-[0.16em] text-slate-400 ${compact ? "text-[10px]" : ""}`}
                    >
                      {item}
                    </span>
                  ))}
                </div>
              </Link>

              <div className="mt-4 flex items-center justify-between gap-3">
                <span className={`min-w-0 break-words leading-5 text-slate-400 ${compact ? "text-xs" : "text-sm"}`}>{statusLabel}</span>
                <button
                  type="button"
                  onClick={() => {
                    if (!window.confirm(`Delete "${song.title}"?`)) {
                      return;
                    }
                    void onDeleteSong(song.songId);
                  }}
                  className="inline-flex h-9 shrink-0 items-center justify-center rounded-full border border-rose-400/18 bg-rose-400/10 px-4 text-[11px] font-semibold uppercase tracking-[0.18em] text-rose-100 transition hover:border-rose-300/35 hover:bg-rose-400/15"
                >
                  Delete
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </GlassPanel>
  );
}
