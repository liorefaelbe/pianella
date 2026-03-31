import type { SongDetail } from "@/types/song";
import { formatTime } from "@/utils/format";

interface PlayerHeaderProps {
  song: SongDetail;
}

export function PlayerHeader({ song }: PlayerHeaderProps) {
  return (
    <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
      <div className="flex items-center gap-4">
        {song.metadata.thumbnailUrl ? (
          <img
            src={song.metadata.thumbnailUrl}
            alt={song.metadata.title}
            className="h-20 w-20 rounded-[24px] border border-white/10 object-cover shadow-glow"
          />
        ) : (
          <div className="h-20 w-20 rounded-[24px] border border-white/10 bg-white/[0.04]" />
        )}

        <div>
          <p className="mb-2 text-xs uppercase tracking-[0.22em] text-slate-400">Now loaded</p>
          <h2 className="font-display text-3xl font-semibold tracking-tight text-white">{song.metadata.title}</h2>
          <p className="mt-1 text-base text-slate-300">{song.metadata.artistName}</p>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <MiniStat label="Runtime" value={formatTime(song.metadata.durationSeconds)} />
        <MiniStat label="Source mode" value={song.metadata.sourceMode} />
        <MiniStat label="Audio" value={song.metadata.audioMode} />
      </div>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[20px] border border-white/10 bg-slate-950/45 px-4 py-3">
      <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500">{label}</p>
      <p className="mt-2 text-sm text-slate-200">{value}</p>
    </div>
  );
}
