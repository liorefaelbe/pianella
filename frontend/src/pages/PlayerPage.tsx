import { startTransition, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { GlassPanel } from "@/components/common/GlassPanel";
import { LevelSelector } from "@/components/controls/LevelSelector";
import { TransportControls } from "@/components/controls/TransportControls";
import { PianoKeyboard } from "@/components/piano/PianoKeyboard";
import { PianoRollCanvas } from "@/components/piano/PianoRollCanvas";
import { ProgressTimeline } from "@/components/timeline/ProgressTimeline";
import { useArrangementTransport } from "@/hooks/useArrangementTransport";
import { useFullscreen } from "@/hooks/useFullscreen";
import { api } from "@/services/api";
import type { ArrangementDetail, ArrangementLevel, SongDetail } from "@/types/song";
import { cn } from "@/utils/cn";
import { formatTime } from "@/utils/format";

const ALLOWED_LEVELS: ArrangementLevel[] = ["level1", "level2", "level3"];

export function PlayerPage() {
  const { songId } = useParams();
  const navigate = useNavigate();
  const [song, setSong] = useState<SongDetail | null>(null);
  const [arrangement, setArrangement] = useState<ArrangementDetail | null>(null);
  const [isSongLoading, setIsSongLoading] = useState(true);
  const [isLevelLoading, setIsLevelLoading] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDetailsOpen, setIsDetailsOpen] = useState(false);
  const fullscreen = useFullscreen<HTMLDivElement>();

  const [selectedLevel, setSelectedLevel] = useState<ArrangementLevel>(() => {
    const requestedLevel = new URLSearchParams(window.location.search).get("level");
    return requestedLevel && ALLOWED_LEVELS.includes(requestedLevel as ArrangementLevel)
      ? (requestedLevel as ArrangementLevel)
      : "level1";
  });

  useEffect(() => {
    if (!songId) {
      return;
    }

    const loadSong = async () => {
      try {
        setIsSongLoading(true);
        const nextSong = await api.getSong(songId);

        if (nextSong.status.state !== "completed") {
          navigate(`/songs/${songId}/processing`, { replace: true });
          return;
        }

        setSong(nextSong);
        setError(null);
        setSelectedLevel((currentLevel) =>
          nextSong.levels.some((level) => level.level === currentLevel) ? currentLevel : (nextSong.levels[0]?.level ?? "level1")
        );
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Unable to load lesson.");
      } finally {
        setIsSongLoading(false);
      }
    };

    void loadSong();
  }, [navigate, songId]);

  useEffect(() => {
    if (song && song.levels.length <= 1) {
      const url = new URL(window.location.href);
      url.searchParams.delete("level");
      window.history.replaceState(window.history.state, "", url);
      return;
    }

    if (fullscreen.isFullscreen) {
      return;
    }

    const url = new URL(window.location.href);
    url.searchParams.set("level", selectedLevel);
    window.history.replaceState(window.history.state, "", url);
  }, [fullscreen.isFullscreen, selectedLevel, song]);

  useEffect(() => {
    if (!songId || !song) {
      return;
    }

    const resolvedLevel = song.levels.some((level) => level.level === selectedLevel)
      ? selectedLevel
      : (song.levels[0]?.level ?? "level1");

    const loadArrangement = async () => {
      try {
        setIsLevelLoading(true);
        const nextArrangement = await api.getSongLevel(songId, resolvedLevel);
        startTransition(() => {
          setArrangement(nextArrangement);
        });
        setError(null);
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Unable to load arrangement.");
      } finally {
        setIsLevelLoading(false);
      }
    };

    void loadArrangement();
  }, [selectedLevel, song, songId]);

  const transport = useArrangementTransport(arrangement?.notes ?? [], arrangement?.durationSeconds ?? song?.metadata.durationSeconds ?? 0, {
    sourceAudioUrl: song?.metadata.sourceAudioUrl,
  });

  if (isSongLoading) {
    return (
      <div className="mx-auto max-w-4xl">
        <GlassPanel eyebrow="Loading" title="Preparing the lesson">
          <p className="text-sm text-slate-400">Loading song metadata and arrangements...</p>
        </GlassPanel>
      </div>
    );
  }

  if (error || !song) {
    return (
      <div className="mx-auto max-w-4xl">
        <GlassPanel eyebrow="Error" title="Unable to load lesson">
          <p className="text-sm text-rose-100">{error ?? "Song data is missing."}</p>
          <Link to="/" className="mt-5 inline-flex text-sm text-slate-400 transition hover:text-white">
            Return home
          </Link>
        </GlassPanel>
      </div>
    );
  }

  const sections = arrangement?.sectionMarkers ?? song.analysis?.sectionMarkers ?? [];
  const displayDuration = arrangement?.durationSeconds ?? song.metadata.durationSeconds;
  const hasMultipleLevels = song.levels.length > 1;

  const handleDeleteSong = async () => {
    if (!window.confirm(`Delete "${song.metadata.title}"?`)) {
      return;
    }

    try {
      setIsDeleting(true);
      await api.deleteSong(song.songId);
      navigate("/", { replace: true });
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unable to delete lesson.");
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="mx-auto w-full max-w-[1900px]">
      <div
        ref={fullscreen.elementRef}
        className={cn(
          "relative h-[calc(100vh-24px)] overflow-hidden rounded-[34px] border border-white/10 bg-[linear-gradient(180deg,rgba(4,7,17,0.98),rgba(3,5,14,1))] shadow-[0_34px_120px_rgba(0,0,0,0.48)]",
          fullscreen.isFullscreen ? "h-screen rounded-none border-0" : ""
        )}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-44 bg-[radial-gradient(circle_at_18%_8%,rgba(192,38,211,0.14),transparent_34%),radial-gradient(circle_at_78%_10%,rgba(37,99,235,0.16),transparent_34%)]" />

        <div className="relative flex h-full flex-col gap-2 px-2 py-2 sm:px-3 sm:py-3">
          <div className="mx-auto flex w-full max-w-[1600px] flex-col gap-2">
            <div className="flex flex-col gap-2 rounded-[26px] border border-white/10 bg-[linear-gradient(180deg,rgba(9,14,29,0.82),rgba(6,9,20,0.7))] p-2.5 shadow-[0_20px_70px_rgba(0,0,0,0.24)] backdrop-blur-xl lg:grid lg:grid-cols-[auto_minmax(0,1fr)_auto] lg:items-center lg:gap-4 lg:px-3">
              <div className="flex items-center gap-2">
                <Link
                  to="/"
                  className="inline-flex items-center justify-center transition hover:scale-[1.03]"
                >
                  <img
                    src="/icon.png"
                    alt="Pianella icon"
                    className="h-24 w-24 object-contain drop-shadow-[0_18px_44px_rgba(0,0,0,0.38)] sm:h-28 sm:w-28 lg:h-32 lg:w-32"
                  />
                </Link>
              </div>

              <div className="min-w-0 px-1">
                <p className="text-[10px] font-medium uppercase tracking-[0.26em] text-slate-500">
                  {song.sourceType === "midi" ? "MIDI Piano Lesson" : "YouTube Beta Lesson"}
                </p>
                <h1 className="mt-1 break-words font-brand text-[clamp(1.7rem,3vw,3.2rem)] font-semibold leading-[0.96] tracking-[0.04em] text-transparent bg-[linear-gradient(180deg,#fff7d6_0%,#f4d07d_48%,#dfaa4b_100%)] bg-clip-text">
                  {song.metadata.title}
                </h1>
              </div>

              <div className="flex flex-col gap-2 lg:items-end">
                {hasMultipleLevels ? (
                  <LevelSelector
                    levels={song.levels}
                    selectedLevel={selectedLevel}
                    onSelect={setSelectedLevel}
                  />
                ) : (
                  <div className="inline-flex h-10 items-center rounded-full border border-[#f5c46b]/20 bg-[#f5c46b]/10 px-4 text-xs font-semibold uppercase tracking-[0.18em] text-[#f9e6b6]">
                    {song.levels[0]?.label ?? "Lesson"}
                  </div>
                )}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setIsDetailsOpen(true)}
                    className="inline-flex h-10 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] px-4 text-xs font-semibold uppercase tracking-[0.18em] text-slate-300 transition hover:border-white/20 hover:text-white"
                  >
                    Info
                  </button>
                  {isLevelLoading ? <span className="text-[11px] uppercase tracking-[0.2em] text-slate-500">Loading level...</span> : null}
                </div>
              </div>
            </div>

            <ProgressTimeline
              currentTime={transport.currentTime}
              duration={transport.duration}
              markers={sections}
              onSeek={transport.seek}
            />
          </div>

          <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-2 overflow-hidden">
            <div className="flex flex-1 flex-col overflow-hidden rounded-[30px] border border-white/10 bg-black/20 shadow-[0_18px_80px_rgba(0,0,0,0.34)]">
              <PianoRollCanvas
                notes={arrangement?.notes ?? []}
                currentTime={transport.currentTime}
                duration={transport.duration}
                sectionMarkers={sections}
                heightClassName="min-h-0 flex-1"
              />
              <PianoKeyboard activePitches={transport.activePitches} />
            </div>

            <TransportControls
              isPlaying={transport.isPlaying}
              currentTime={transport.currentTime}
              duration={transport.duration}
              speed={transport.speed}
              volume={transport.volume}
              soundMode={transport.soundMode}
              sampleState={transport.sampleState}
              sampleError={transport.sampleError}
              hasSourceAudio={song.metadata.hasSourceAudio}
              isFullscreen={fullscreen.isFullscreen}
              onTogglePlayback={transport.togglePlayback}
              onRestart={transport.restart}
              onSpeedChange={transport.setSpeed}
              onVolumeChange={transport.setVolume}
              onSoundModeChange={transport.setSoundMode}
              onToggleFullscreen={fullscreen.toggleFullscreen}
            />
          </div>
        </div>

        <div
          className={cn(
            "absolute inset-0 z-40 bg-black/72 transition duration-300",
            isDetailsOpen ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0"
          )}
          onClick={() => setIsDetailsOpen(false)}
        />

        <aside
          className={cn(
            "absolute inset-y-0 right-0 z-50 w-full max-w-[360px] border-l border-white/10 bg-[linear-gradient(180deg,rgba(6,10,22,0.98),rgba(4,7,17,0.98))] p-4 shadow-[0_0_80px_rgba(0,0,0,0.45)] backdrop-blur-2xl transition duration-300 sm:p-5",
            isDetailsOpen ? "translate-x-0" : "translate-x-full"
          )}
        >
          <div className="flex h-full flex-col">
            <div className="mb-5 flex items-start justify-between gap-4">
              <div className="min-w-0">
                <p className="text-xs uppercase tracking-[0.22em] text-slate-500">Lesson Details</p>
                <h3 className="mt-2 break-words font-brand text-[2.2rem] font-semibold leading-[0.95] tracking-[0.04em] text-[#f6d27a]">
                  {song.metadata.title}
                </h3>
                <p className="mt-2 text-sm text-slate-400">{song.metadata.artistName}</p>
              </div>

              <button
                type="button"
                onClick={() => setIsDetailsOpen(false)}
                className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-2 text-xs uppercase tracking-[0.18em] text-slate-300 transition hover:border-white/20 hover:text-white"
              >
                Close
              </button>
            </div>

            <div className="scrollbar-thin flex-1 space-y-5 overflow-y-auto pr-1">
              <GlassPanel eyebrow="Source" title="Input">
                <div className="space-y-3 text-sm text-slate-300">
                  <p className="break-words">{song.metadata.sourceLabel}</p>
                  {song.metadata.originalFileName ? <p className="break-all">{song.metadata.originalFileName}</p> : null}
                  <div className="grid gap-3 text-sm text-slate-400 sm:grid-cols-2">
                    <div>
                      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Duration</p>
                      <p className="mt-1 text-white">{formatTime(displayDuration)}</p>
                    </div>
                    <div>
                      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Tempo</p>
                      <p className="mt-1 text-white">{song.analysis ? `${song.analysis.bpm} BPM` : "Pending"}</p>
                    </div>
                    <div>
                      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Key</p>
                      <p className="mt-1 text-white">{song.analysis?.keySignature ?? "Unknown"}</p>
                    </div>
                    <div>
                      <p className="text-xs uppercase tracking-[0.18em] text-slate-500">Mode</p>
                      <p className="mt-1 break-words text-white">{song.analysis?.analysisMode ?? "Pending"}</p>
                    </div>
                  </div>
                  {song.youtubeUrl ? (
                    <a href={song.youtubeUrl} target="_blank" rel="noreferrer" className="text-sky-200 transition hover:text-white">
                      Open original YouTube URL
                    </a>
                  ) : null}
                </div>
              </GlassPanel>
              {sections.length > 0 ? (
                <GlassPanel eyebrow="Sections">
                  <div className="space-y-3">
                    {sections.map((marker) => (
                      <button
                        key={`${marker.label}-${marker.startSeconds}`}
                        type="button"
                        onClick={() => {
                          transport.seek(marker.startSeconds);
                          setIsDetailsOpen(false);
                        }}
                        className="flex w-full items-center justify-between rounded-[20px] border border-white/10 bg-slate-950/55 px-4 py-3 text-left transition hover:border-white/20 hover:bg-white/[0.04]"
                      >
                        <span className="flex items-center gap-3 text-sm text-white">
                          <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: marker.color }} />
                          {marker.label}
                        </span>
                        <span className="text-xs uppercase tracking-[0.18em] text-slate-500">
                          {marker.startSeconds.toFixed(1)}s
                        </span>
                      </button>
                    ))}
                  </div>
                </GlassPanel>
              ) : null}

              <button
                type="button"
                onClick={() => void handleDeleteSong()}
                disabled={isDeleting}
                className="inline-flex h-12 w-full items-center justify-center rounded-full border border-rose-400/20 bg-rose-400/10 px-5 text-sm font-semibold uppercase tracking-[0.18em] text-rose-100 transition hover:border-rose-300/35 hover:bg-rose-400/15 disabled:cursor-not-allowed disabled:opacity-70"
              >
                {isDeleting ? "Deleting..." : "Delete Lesson"}
              </button>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
