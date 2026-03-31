from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from app.core.exceptions import ValidationError
from app.models.domain import IngestionResult

TITLE_WORDS = [
    "Nocturne",
    "Aurora",
    "Velvet",
    "Neon",
    "Cascade",
    "Orbit",
    "Starlight",
    "Echo",
    "Atlas",
    "Mirage",
    "Solstice",
    "Harbor",
]
TITLE_SUFFIXES = ["Sketch", "Session", "Pulse", "Drive", "Bloom", "Memoir", "Voyage"]
ARTIST_NAMES = [
    "Lumen Arcade",
    "The Midnight Keys",
    "Atlas Harbor",
    "Electric Reverie",
    "Northbound Lines",
    "Velour Studio",
]


class YouTubeIngestor:
    def __init__(self, audio_dir: Path, media_audio_prefix: str, enable_yt_dlp: bool = False) -> None:
        self.audio_dir = audio_dir
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.media_audio_prefix = media_audio_prefix.rstrip("/")
        self.enable_yt_dlp = enable_yt_dlp

    def preview(self, youtube_url: str) -> IngestionResult:
        video_id, canonical_url = self._extract_video_reference(youtube_url)
        if self.enable_yt_dlp:
            yt_dlp_result = self._try_yt_dlp_lookup(canonical_url)
            if yt_dlp_result is not None:
                return yt_dlp_result
        return self._build_mock_result(youtube_url=youtube_url, video_id=video_id, canonical_url=canonical_url)

    def ingest(self, youtube_url: str) -> IngestionResult:
        video_id, canonical_url = self._extract_video_reference(youtube_url)

        if self.enable_yt_dlp:
            yt_dlp_result = self._try_yt_dlp_download(canonical_url, video_id)
            if yt_dlp_result is not None:
                return yt_dlp_result

        return self._build_mock_result(youtube_url=youtube_url, video_id=video_id, canonical_url=canonical_url)

    def _extract_video_reference(self, youtube_url: str) -> tuple[str, str]:
        parsed = urlparse(youtube_url)
        hostname = (parsed.hostname or "").lower()

        if hostname in {"youtu.be", "www.youtu.be"}:
            video_id = parsed.path.strip("/")
        elif "shorts" in parsed.path:
            video_id = parsed.path.strip("/").split("/")[-1]
        else:
            video_id = parse_qs(parsed.query).get("v", [""])[0]

        if not video_id:
            raise ValidationError("The YouTube URL is missing a video identifier.")

        sanitized_video_id = "".join(character for character in video_id if character.isalnum() or character in {"-", "_"})
        if not sanitized_video_id:
            raise ValidationError("The YouTube URL contains an invalid video identifier.")

        canonical_url = f"https://www.youtube.com/watch?v={sanitized_video_id}"
        return sanitized_video_id, canonical_url

    def _build_mock_result(self, youtube_url: str, video_id: str, canonical_url: str) -> IngestionResult:
        seed = int(sha256(video_id.encode("utf-8")).hexdigest()[:8], 16)
        title = f"{TITLE_WORDS[seed % len(TITLE_WORDS)]} {TITLE_SUFFIXES[(seed // 7) % len(TITLE_SUFFIXES)]}"
        artist_name = ARTIST_NAMES[(seed // 13) % len(ARTIST_NAMES)]
        duration_seconds = 50 + (seed % 25)
        thumbnail_url = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"

        return IngestionResult(
            youtube_url=youtube_url,
            video_id=video_id,
            canonical_url=canonical_url,
            title=title,
            artist_name=artist_name,
            duration_seconds=float(duration_seconds),
            thumbnail_url=thumbnail_url,
            audio_mode="deterministic-mock-pipeline",
            audio_file_path=None,
            source_audio_url=None,
            source_metadata={
                "source": "mock",
                "video_id": video_id,
                "canonical_url": canonical_url,
            },
        )

    def _try_yt_dlp_lookup(self, canonical_url: str) -> IngestionResult | None:
        try:
            import yt_dlp  # type: ignore
        except ImportError:
            return None

        try:
            with yt_dlp.YoutubeDL(
                {
                    "quiet": True,
                    "skip_download": True,
                    "extract_flat": False,
                    "no_warnings": True,
                }
            ) as downloader:
                info = downloader.extract_info(canonical_url, download=False)
        except Exception:
            return None

        video_id = str(info.get("id") or "")
        if not video_id:
            return None

        return IngestionResult(
            youtube_url=canonical_url,
            video_id=video_id,
            canonical_url=canonical_url,
            title=str(info.get("title") or "Untitled YouTube Track"),
            artist_name=str(info.get("uploader") or "Unknown Artist"),
            duration_seconds=float(info.get("duration") or 60.0),
            thumbnail_url=str(info.get("thumbnail") or "") or None,
            audio_mode="yt-dlp-metadata",
            audio_file_path=None,
            source_audio_url=None,
            source_metadata={
                "source": "yt-dlp",
                "video_id": video_id,
            },
        )

    def _try_yt_dlp_download(self, canonical_url: str, video_id: str) -> IngestionResult | None:
        try:
            import yt_dlp  # type: ignore
        except ImportError:
            return None

        output_template = str(self.audio_dir / f"{video_id}.%(ext)s")
        existing_file = self._resolve_downloaded_audio(video_id)
        info = None

        try:
            if existing_file is None:
                with yt_dlp.YoutubeDL(
                    {
                        "quiet": True,
                        "format": "bestaudio/best",
                        "outtmpl": output_template,
                        "noplaylist": True,
                        "no_warnings": True,
                        "postprocessors": [
                            {
                                "key": "FFmpegExtractAudio",
                                "preferredcodec": "mp3",
                                "preferredquality": "192",
                            }
                        ],
                    }
                ) as downloader:
                    info = downloader.extract_info(canonical_url, download=True)
                existing_file = self._resolve_downloaded_audio(video_id)
            else:
                info = self._try_yt_dlp_lookup(canonical_url)
        except Exception:
            return None

        if existing_file is None:
            return None

        if isinstance(info, IngestionResult):
            title = info.title
            artist_name = info.artist_name
            duration_seconds = info.duration_seconds
            thumbnail_url = info.thumbnail_url
        else:
            title = str((info or {}).get("title") or "Untitled YouTube Track")
            artist_name = str((info or {}).get("uploader") or "Unknown Artist")
            duration_seconds = float((info or {}).get("duration") or 60.0)
            thumbnail_url = str((info or {}).get("thumbnail") or "") or None

        return IngestionResult(
            youtube_url=canonical_url,
            video_id=video_id,
            canonical_url=canonical_url,
            title=title,
            artist_name=artist_name,
            duration_seconds=duration_seconds,
            thumbnail_url=thumbnail_url,
            audio_mode="yt-dlp-downloaded-source-audio",
            audio_file_path=str(existing_file),
            source_audio_url=f"{self.media_audio_prefix}/{existing_file.name}",
            source_metadata={
                "source": "yt-dlp",
                "video_id": video_id,
                "audio_file": existing_file.name,
            },
        )

    def _resolve_downloaded_audio(self, video_id: str) -> Path | None:
        candidates = sorted(self.audio_dir.glob(f"{video_id}.*"))
        if not candidates:
            return None

        for extension in ("mp3", "m4a", "webm", "wav", "ogg"):
            for candidate in candidates:
                if candidate.suffix.lower() == f".{extension}":
                    return candidate
        return candidates[0]
