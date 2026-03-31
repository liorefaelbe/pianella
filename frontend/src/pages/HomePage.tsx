import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import { RecentSongsList } from "@/features/song-browser/RecentSongsList";
import { SongSubmitForm } from "@/features/submit-song/SongSubmitForm";
import { api } from "@/services/api";
import type { SongSummary } from "@/types/song";
import { cn } from "@/utils/cn";

export function HomePage() {
  const navigate = useNavigate();
  const [songs, setSongs] = useState<SongSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isLibraryOpen, setIsLibraryOpen] = useState(false);

  useEffect(() => {
    const loadSongs = async () => {
      try {
        const response = await api.listSongs();
        setSongs(response);
        setError(null);
      } catch (requestError) {
        setError(requestError instanceof Error ? requestError.message : "Unable to load songs.");
      } finally {
        setIsLoading(false);
      }
    };

    void loadSongs();
  }, []);

  const handleUploadMidi = async (file: File, title?: string) => {
    const response = await api.uploadMidi(file, title);
    navigate(`/songs/${response.songId}/processing`);
  };

  const handleAnalyzeYoutube = async (youtubeUrl: string) => {
    const response = await api.analyzeSong({ youtubeUrl });
    navigate(`/songs/${response.songId}/processing`);
  };

  const handleDeleteSong = async (songId: string) => {
    await api.deleteSong(songId);
    setSongs((currentSongs) => currentSongs.filter((song) => song.songId !== songId));
  };

  const shouldShowLibrary = isLoading || Boolean(error) || songs.length > 0;

  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_18%_20%,rgba(192,38,211,0.28),transparent_30%),radial-gradient(circle_at_82%_22%,rgba(37,99,235,0.28),transparent_32%),radial-gradient(circle_at_50%_10%,rgba(34,211,238,0.14),transparent_18%),linear-gradient(180deg,#040612_0%,#091022_48%,#06152d_100%)]" />
      <img
        src="/piano.png"
        alt="Pianella grand piano artwork"
        className="pointer-events-none absolute left-1/2 top-[30%] z-0 w-[min(990px,76vw)] -translate-x-1/2 -translate-y-1/2 object-contain opacity-95 brightness-[1.06] saturate-[1.16] contrast-[1.04] drop-shadow-[0_32px_96px_rgba(0,0,0,0.34)]"
      />

      <section className="relative z-10 flex min-h-[calc(100vh-230px)] items-center justify-center px-4 text-center sm:px-8 lg:px-12">
        <div className="w-full max-w-[1120px] px-2">
          <div className="relative mx-auto max-w-[980px] px-6 py-8 sm:px-10 sm:py-10">
            <div className="pointer-events-none absolute inset-x-[2%] inset-y-[8%] rounded-[999px] bg-[radial-gradient(circle_at_center,rgba(6,9,20,0.88),rgba(6,9,20,0.56)_34%,rgba(6,9,20,0.2)_58%,transparent_78%)] blur-[64px]" />
            <div className="pointer-events-none absolute inset-x-[18%] inset-y-[22%] rounded-[999px] bg-[radial-gradient(circle_at_center,rgba(10,14,28,0.54),rgba(10,14,28,0.12)_60%,transparent_82%)] blur-[44px]" />

            <div className="relative">
              <p className="mx-auto w-fit rounded-full border border-[#f7cd7b]/22 bg-[#f7cd7b]/8 px-4 py-1.5 text-[10px] font-semibold uppercase tracking-[0.3em] text-[#f7cd7b] backdrop-blur-sm">
                Piano Lesson Studio
              </p>

              <h1 className="mt-8 font-logo text-[clamp(4.9rem,10.5vw,8.15rem)] font-black leading-[0.94] tracking-[0.02em] text-transparent bg-[linear-gradient(180deg,#fff8dc_0%,#f4d07d_48%,#dfaa4b_100%)] bg-clip-text drop-shadow-[0_6px_16px_rgba(0,0,0,0.74)]">
                Pianella
              </h1>

              <p className="mt-4 text-sm font-medium uppercase tracking-[0.26em] text-white [text-shadow:0_4px_12px_rgba(0,0,0,0.72),0_0_12px_rgba(255,255,255,0.7),0_0_28px_rgba(255,255,255,0.28)]">
                MIDI first. YouTube is optional beta.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="relative z-20 w-full px-4 pb-8 sm:px-8 lg:px-12">
        <div className="mx-auto w-full max-w-[1640px]">
          <SongSubmitForm onUploadMidi={handleUploadMidi} onAnalyzeYoutube={handleAnalyzeYoutube} />
        </div>
      </section>

      {shouldShowLibrary ? (
        <div className="pointer-events-none fixed left-0 top-6 z-40 hidden lg:block">
          <div className="pointer-events-auto relative h-[calc(100vh-48px)] w-[638px] overflow-hidden">
            <div
              className={cn(
                "absolute inset-y-0 left-0 flex will-change-transform transition-transform duration-300 ease-out",
                isLibraryOpen ? "translate-x-0" : "-translate-x-[546px]",
              )}
            >
              <RecentSongsList
                songs={songs}
                isLoading={isLoading}
                error={error}
                onDeleteSong={handleDeleteSong}
                compact
                className="h-full w-[546px] rounded-l-none rounded-r-[28px] border-l-0 bg-[linear-gradient(180deg,rgba(8,12,25,0.98),rgba(6,9,20,0.96))] shadow-[0_24px_90px_rgba(0,0,0,0.42)]"
              />

              <button
                type="button"
                onClick={() => setIsLibraryOpen((current) => !current)}
                className="mt-8 flex h-44 w-20 items-center justify-center rounded-r-[24px] border border-white/10 border-l-0 bg-[linear-gradient(180deg,rgba(10,15,31,0.99),rgba(7,11,23,0.97))] px-2 text-[18px] font-semibold uppercase tracking-[0.2em] text-slate-200 shadow-[0_18px_60px_rgba(0,0,0,0.28)] transition hover:text-white"
              >
                <span className="[writing-mode:vertical-rl]">{isLibraryOpen ? "Close Lessons" : "Open Lessons"}</span>
              </button>
            </div>
          </div>
        </div>
      ) : null}

      {shouldShowLibrary ? (
        <section className="relative z-20 px-4 pb-6 lg:hidden">
          <RecentSongsList
            songs={songs}
            isLoading={isLoading}
            error={error}
            onDeleteSong={handleDeleteSong}
            compact
            className="mx-auto mt-2 w-full max-w-[960px]"
          />
        </section>
      ) : null}
    </div>
  );
}
