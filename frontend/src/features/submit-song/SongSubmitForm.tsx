import { useRef, useState, type ChangeEvent, type FormEvent } from "react";

interface SongSubmitFormProps {
  onUploadMidi: (file: File, title?: string) => Promise<void>;
  onAnalyzeYoutube: (youtubeUrl: string) => Promise<void>;
}

export function SongSubmitForm({ onUploadMidi, onAnalyzeYoutube }: SongSubmitFormProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [lessonTitle, setLessonTitle] = useState("");
  const [youtubeUrl, setYoutubeUrl] = useState("");
  const [isYoutubeOpen, setIsYoutubeOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const nextFile = event.target.files?.[0] ?? null;
    setSelectedFile(nextFile);
    if (nextFile && !lessonTitle.trim()) {
      const suggestedName = nextFile.name.replace(/\.[^/.]+$/, "").replace(/[-_]+/g, " ").trim();
      setLessonTitle(suggestedName);
    }
    setError(null);
  };

  const handleMidiSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (!selectedFile) {
      setError("Choose a MIDI file to create a piano lesson.");
      return;
    }

    try {
      setIsSubmitting(true);
      await onUploadMidi(selectedFile, lessonTitle.trim() || undefined);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Unable to process the uploaded MIDI file.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleYouTubeSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (!youtubeUrl.trim()) {
      setError("Paste a YouTube URL to try the beta analysis path.");
      return;
    }

    try {
      setIsSubmitting(true);
      await onAnalyzeYoutube(youtubeUrl.trim());
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Unable to start the YouTube analysis.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="space-y-3">
      <form
        onSubmit={handleMidiSubmit}
        className="rounded-[28px] border border-white/10 bg-[linear-gradient(180deg,rgba(7,11,23,0.96),rgba(5,8,18,0.9))] p-4 shadow-[0_22px_80px_rgba(2,6,23,0.28)] sm:p-5"
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".mid,.midi"
          onChange={handleFileChange}
          className="hidden"
        />

        <div className="grid gap-4 xl:grid-cols-[minmax(0,1.2fr)_minmax(360px,0.8fr)] xl:items-stretch">
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="flex w-full flex-col items-center justify-center rounded-[24px] border border-dashed border-[#f5c46b]/24 bg-[radial-gradient(circle_at_top,rgba(245,196,107,0.12),transparent_56%)] px-5 py-8 text-center transition hover:border-[#f5c46b]/42 hover:bg-white/[0.03]"
          >
            <span className="rounded-full border border-[#f5c46b]/18 bg-[#f5c46b]/8 px-4 py-1.5 text-[10px] font-semibold uppercase tracking-[0.28em] text-[#f5c46b]">
              Recommended
            </span>
            <span className="mt-4 font-display text-[clamp(1.5rem,3vw,2.2rem)] font-semibold tracking-tight text-white">
              Upload MIDI
            </span>
            <span className="mt-2 max-w-2xl text-sm leading-6 text-slate-400 sm:text-base">
              The cleanest way to get a usable piano lesson with proper timing, note lengths, and arrangement levels.
            </span>
            <span className="mt-5 rounded-full border border-white/10 bg-white/[0.06] px-5 py-3 text-sm font-medium text-white">
              {selectedFile ? selectedFile.name : "Choose .mid or .midi"}
            </span>
          </button>

          <div className="flex flex-col justify-between gap-4 rounded-[24px] border border-white/8 bg-black/20 p-4">
            <label className="block">
              <span className="mb-2 block text-xs font-medium uppercase tracking-[0.24em] text-slate-500">
                Lesson Name
              </span>
              <input
                type="text"
                value={lessonTitle}
                onChange={(event) => setLessonTitle(event.target.value)}
                placeholder="Choose a lesson name"
                className="h-12 w-full rounded-[18px] border border-white/10 bg-black/20 px-4 text-white outline-none transition placeholder:text-slate-500 focus:border-[#f5c46b]/34"
              />
            </label>

            <div className="space-y-2">
              <p className="text-sm font-medium text-white">Built for clean piano lessons</p>
              <p className="text-sm leading-6 text-slate-400">
                Best timing accuracy, playable arrangements, and the strongest lesson results.
              </p>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex h-12 items-center justify-center rounded-full bg-[linear-gradient(90deg,#fff0bf,#f5c46b,#e6a23c)] px-7 text-sm font-semibold text-slate-950 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-70"
            >
              {isSubmitting ? "Creating Lesson..." : "Create Lesson"}
            </button>
          </div>
        </div>
      </form>

      <div className="rounded-[22px] border border-white/8 bg-white/[0.03] p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm font-medium text-white">Need YouTube anyway?</p>
            <p className="mt-1 text-sm text-slate-400">
              This path stays available, but it is still less accurate than MIDI.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setIsYoutubeOpen((current) => !current)}
            className="inline-flex h-10 items-center justify-center rounded-full border border-white/10 bg-white/[0.04] px-5 text-sm font-medium text-slate-200 transition hover:border-white/20 hover:text-white"
          >
            {isYoutubeOpen ? "Hide YouTube Beta" : "Open YouTube Beta"}
          </button>
        </div>

        {isYoutubeOpen ? (
          <form onSubmit={handleYouTubeSubmit} className="mt-4 space-y-4 border-t border-white/8 pt-4">
            <div className="rounded-[18px] border border-white/10 bg-black/20 p-2">
              <input
                type="url"
                value={youtubeUrl}
                onChange={(event) => setYoutubeUrl(event.target.value)}
                placeholder="https://www.youtube.com/watch?v=..."
                className="h-12 w-full rounded-[14px] border border-transparent bg-transparent px-4 text-base text-white outline-none placeholder:text-slate-500"
              />
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex h-10 items-center justify-center rounded-full border border-fuchsia-300/18 bg-fuchsia-400/10 px-5 text-sm font-semibold text-fuchsia-50 transition hover:border-fuchsia-200/40 hover:bg-fuchsia-400/15 disabled:cursor-not-allowed disabled:opacity-70"
              >
                {isSubmitting ? "Analyzing..." : "Try YouTube Beta"}
              </button>
            </div>
          </form>
        ) : null}
      </div>

      {error ? (
        <div className="rounded-2xl border border-rose-400/30 bg-rose-400/10 px-4 py-3 text-sm text-rose-100">{error}</div>
      ) : null}
    </div>
  );
}
