import { useEffect } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { GlassPanel } from "@/components/common/GlassPanel";
import { StatusBadge } from "@/components/common/StatusBadge";
import { useSongStatus } from "@/hooks/useSongStatus";
import type { ProcessingStage } from "@/types/song";
import { titleCaseStage } from "@/utils/format";

const STAGES: ProcessingStage[] = [
  "queued",
  "upload",
  "ingestion",
  "parsing",
  "analysis",
  "transcription",
  "arrangement",
  "export",
  "completed",
];

export function ProcessingPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const { data, isLoading, error } = useSongStatus(songId);

  useEffect(() => {
    if (data?.status.state === "completed" && songId) {
      const timer = window.setTimeout(() => navigate(`/songs/${songId}`, { replace: true }), 500);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [data?.status.state, navigate, songId]);

  return (
    <div className="mx-auto w-full max-w-4xl">
      <GlassPanel eyebrow="Processing" title={data?.title ?? "Preparing piano lesson"}>
        {isLoading ? <p className="text-sm text-slate-400">Connecting to backend...</p> : null}
        {error ? (
          <div className="rounded-[22px] border border-rose-400/30 bg-rose-400/10 p-4 text-sm text-rose-100">
            {error}
          </div>
        ) : null}

        {data ? (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge state={data.status.state} />
              <span className="text-sm uppercase tracking-[0.18em] text-slate-400">
                {titleCaseStage(data.status.stage)}
              </span>
            </div>

            <div>
              <div className="mb-3 flex items-center justify-between text-sm text-slate-400">
                <span>{data.status.message}</span>
                <span>{Math.round(data.status.progress * 100)}%</span>
              </div>
              <div className="h-3 overflow-hidden rounded-full bg-white/5">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-cyan-400 via-sky-400 to-fuchsia-500 transition-all"
                  style={{ width: `${Math.min(100, Math.round(data.status.progress * 100))}%` }}
                />
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {STAGES.map((stage) => {
                const isActive = stage === data.status.stage;
                const isComplete = STAGES.indexOf(stage) <= STAGES.indexOf(data.status.stage);
                return (
                  <div
                    key={stage}
                    className={`rounded-[22px] border p-4 ${
                      isActive
                        ? "border-cyan-300/30 bg-cyan-400/10"
                        : isComplete
                          ? "border-emerald-300/20 bg-emerald-400/5"
                          : "border-white/10 bg-slate-950/45"
                    }`}
                  >
                    <p className="text-xs uppercase tracking-[0.18em] text-slate-400">{titleCaseStage(stage)}</p>
                    <p className="mt-2 text-sm text-slate-200">
                      {isActive ? "In progress now" : isComplete ? "Completed" : "Pending"}
                    </p>
                  </div>
                );
              })}
            </div>

            {data.status.state === "failed" ? (
              <div className="rounded-[22px] border border-rose-400/25 bg-rose-400/10 p-4 text-sm text-rose-100">
                {data.status.errorMessage ?? "Processing failed."}
              </div>
            ) : null}

            <div className="flex items-center justify-between gap-3 pt-2">
              <Link to="/" className="text-sm text-slate-400 transition hover:text-white">
                Back home
              </Link>
              {data.status.state === "completed" && songId ? (
                <Link
                  to={`/songs/${songId}`}
                  className="rounded-full bg-white px-4 py-2 text-sm font-medium text-slate-950 transition hover:brightness-110"
                >
                  Open player
                </Link>
              ) : null}
            </div>
          </div>
        ) : null}
      </GlassPanel>
    </div>
  );
}
