from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os


def _resolve_backend_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _get_env(primary: str, default: str, legacy: str | None = None) -> str:
    if value := os.getenv(primary):
        return value
    if legacy and (legacy_value := os.getenv(legacy)):
        return legacy_value
    return default


@dataclass(slots=True)
class Settings:
    app_name: str = "pianella API"
    api_prefix: str = "/api"
    backend_root: Path = field(default_factory=_resolve_backend_root)
    data_dir: Path = field(default_factory=lambda: _resolve_backend_root() / "data")
    songs_dir: Path = field(default_factory=lambda: _resolve_backend_root() / "data" / "songs")
    audio_dir: Path = field(default_factory=lambda: _resolve_backend_root() / "data" / "audio")
    uploads_dir: Path = field(default_factory=lambda: _resolve_backend_root() / "data" / "uploads")
    media_audio_prefix: str = "/media/audio"
    allowed_origins: list[str] = field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ]
    )
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    enable_yt_dlp: bool = True
    stage_latency_seconds: float = 0.35
    seed_demo_song: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        backend_root = _resolve_backend_root()
        data_dir = Path(_get_env("PIANELLA_DATA_DIR", str(backend_root / "data"), "YTPV_DATA_DIR")).resolve()
        songs_dir = data_dir / "songs"
        audio_dir = data_dir / "audio"
        uploads_dir = data_dir / "uploads"
        allowed_origins = _get_env(
            "PIANELLA_ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
            "YTPV_ALLOWED_ORIGINS",
        )

        return cls(
            app_name=_get_env("PIANELLA_APP_NAME", "pianella API", "YTPV_APP_NAME"),
            api_prefix=_get_env("PIANELLA_API_PREFIX", "/api", "YTPV_API_PREFIX"),
            backend_root=backend_root,
            data_dir=data_dir,
            songs_dir=songs_dir,
            audio_dir=audio_dir,
            uploads_dir=uploads_dir,
            media_audio_prefix=_get_env("PIANELLA_MEDIA_AUDIO_PREFIX", "/media/audio", "YTPV_MEDIA_AUDIO_PREFIX"),
            allowed_origins=[origin.strip() for origin in allowed_origins.split(",") if origin.strip()],
            api_host=_get_env("PIANELLA_API_HOST", "0.0.0.0", "YTPV_API_HOST"),
            api_port=int(_get_env("PIANELLA_API_PORT", "8000", "YTPV_API_PORT")),
            enable_yt_dlp=_get_env("PIANELLA_ENABLE_YTDLP", "true", "YTPV_ENABLE_YTDLP").lower() == "true",
            stage_latency_seconds=float(_get_env("PIANELLA_STAGE_LATENCY", "0.35", "YTPV_STAGE_LATENCY")),
            seed_demo_song=_get_env("PIANELLA_SEED_DEMO", "true", "YTPV_SEED_DEMO").lower() != "false",
        )


def get_settings() -> Settings:
    settings = Settings.from_env()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.songs_dir.mkdir(parents=True, exist_ok=True)
    settings.audio_dir.mkdir(parents=True, exist_ok=True)
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    return settings
