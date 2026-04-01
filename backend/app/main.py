from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.pipelines.analysis.tempo import TempoEstimator
from app.pipelines.arrangement.midi_lessons import MidiLessonBuilder
from app.pipelines.arrangement.strategies import ArrangementEngine
from app.pipelines.export.serializer import SongExporter
from app.pipelines.ingestion.youtube import YouTubeIngestor
from app.pipelines.parsing.midi_parser import MidiSongParser
from app.pipelines.transcription.mock_transcriber import MockTranscriber
from app.services.song_repository import SongRepository
from app.services.song_service import SongService


def build_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_settings.data_dir.mkdir(parents=True, exist_ok=True)
    resolved_settings.songs_dir.mkdir(parents=True, exist_ok=True)
    resolved_settings.audio_dir.mkdir(parents=True, exist_ok=True)
    resolved_settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    app = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount(
        resolved_settings.media_audio_prefix,
        StaticFiles(directory=resolved_settings.audio_dir),
        name="media-audio",
    )

    repository = SongRepository(resolved_settings.songs_dir)
    service = SongService(
        settings=resolved_settings,
        repository=repository,
        ingestor=YouTubeIngestor(
            audio_dir=resolved_settings.audio_dir,
            media_audio_prefix=resolved_settings.media_audio_prefix,
            enable_yt_dlp=resolved_settings.enable_yt_dlp,
        ),
        tempo_estimator=TempoEstimator(),
        transcriber=MockTranscriber(),
        arranger=ArrangementEngine(),
        midi_lesson_builder=MidiLessonBuilder(),
        exporter=SongExporter(),
        midi_parser=MidiSongParser(),
    )
    app.state.song_service = service

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.on_event("startup")
    async def seed_demo_song() -> None:
        service.ensure_seed_song()

    app.include_router(router, prefix=resolved_settings.api_prefix)
    return app


app = build_app()
