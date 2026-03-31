import { GlassPanel } from "@/components/common/GlassPanel";
import type { ArrangementDetail, SongAnalysis, SongMetadata } from "@/types/song";
import { formatTime } from "@/utils/format";

interface ArrangementInsightsProps {
  metadata: SongMetadata;
  analysis?: SongAnalysis | null;
  arrangement?: ArrangementDetail | null;
}

export function ArrangementInsights({ metadata, analysis, arrangement }: ArrangementInsightsProps) {
  return (
    <GlassPanel eyebrow="Playback" title="Profile">
      <div className="grid gap-3 sm:grid-cols-2">
        <InfoCard label="Duration" value={formatTime(arrangement?.durationSeconds ?? metadata.durationSeconds)} />
        <InfoCard label="Audio mode" value={metadata.audioMode} />
        <InfoCard label="Key" value={analysis?.keySignature ?? "Unknown"} />
        <InfoCard label="Tempo" value={analysis ? `${analysis.bpm} BPM` : "Pending"} />
        <InfoCard label="Polyphony" value={arrangement ? arrangement.maxPolyphony.toString() : "Pending"} />
        <InfoCard label="Bars" value={analysis ? analysis.totalBars.toString() : "Pending"} />
      </div>

      {arrangement ? (
        <div className="mt-3 rounded-[20px] border border-white/10 bg-slate-950/55 px-4 py-3">
          <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Current arrangement</p>
          <p className="mt-2 break-words text-base font-semibold text-white">{arrangement.label}</p>
          <p className="mt-2 break-words text-sm leading-6 text-slate-300">{arrangement.description}</p>
        </div>
      ) : null}
    </GlassPanel>
  );
}

function InfoCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[20px] border border-white/10 bg-slate-950/55 px-4 py-3">
      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">{label}</p>
      <p className="mt-2 break-words text-sm font-medium leading-6 text-white">{value}</p>
    </div>
  );
}
