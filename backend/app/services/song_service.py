from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from time import sleep
from uuid import uuid4

from app.core.config import Settings
from app.core.exceptions import ProcessingError
from app.models.domain import ProcessingSnapshot
from app.models.enums import ProcessingStage, ProcessingState
from app.pipelines.arrangement.midi_lessons import MidiLessonBuilder
from app.pipelines.analysis.tempo import TempoEstimator
from app.pipelines.arrangement.strategies import ArrangementEngine
from app.pipelines.export.serializer import SongExporter
from app.pipelines.ingestion.youtube import YouTubeIngestor
from app.pipelines.parsing.midi_parser import MidiSongParser
from app.pipelines.transcription.mock_transcriber import MockTranscriber
from app.schemas.song import AnalyzeSongRequest, AnalyzeSongResponse, SongDetailSchema, SongRecordSchema, SongStatusResponse, SongSummarySchema
from app.services.song_repository import SongRepository


class SongService:
    def __init__(
        self,
        settings: Settings,
        repository: SongRepository,
        ingestor: YouTubeIngestor,
        tempo_estimator: TempoEstimator,
        transcriber: MockTranscriber,
        arranger: ArrangementEngine,
        midi_lesson_builder: MidiLessonBuilder,
        exporter: SongExporter,
        midi_parser: MidiSongParser,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.ingestor = ingestor
        self.tempo_estimator = tempo_estimator
        self.transcriber = transcriber
        self.arranger = arranger
        self.midi_lesson_builder = midi_lesson_builder
        self.exporter = exporter
        self.midi_parser = midi_parser

    def ensure_seed_song(self) -> None:
        if not self.settings.seed_demo_song:
            return
        if self.repository.list():
            return
        demo_url = "https://www.youtube.com/watch?v=Qm4l6Y8mZ2A"
        preview = self.ingestor.preview(demo_url)
        song_id = "demo-neon-session"
        initial_record = self._build_processing_record(
            song_id=song_id,
            source_type="youtube",
            youtube_url=demo_url,
            title=preview.title,
            artist_name=preview.artist_name,
            duration_seconds=preview.duration_seconds,
            thumbnail_url=preview.thumbnail_url,
        )
        self.repository.save(initial_record)
        self.process_song(song_id)

    def create_song_job(self, payload: AnalyzeSongRequest) -> AnalyzeSongResponse:
        preview = self.ingestor.preview(payload.youtube_url)
        song_id = f"song-{uuid4().hex[:12]}"
        record = self._build_processing_record(
            song_id=song_id,
            source_type="youtube",
            youtube_url=payload.youtube_url,
            title=preview.title,
            artist_name=preview.artist_name,
            duration_seconds=preview.duration_seconds,
            thumbnail_url=preview.thumbnail_url,
        )
        self.repository.save(record)
        return AnalyzeSongResponse(song_id=song_id, title=preview.title, status=ProcessingState.processing)

    def create_upload_job(self, *, file_name: str, content: bytes, title: str | None = None) -> AnalyzeSongResponse:
        suffix = Path(file_name).suffix.lower()
        if suffix not in {".mid", ".midi"}:
            raise ProcessingError("Only MIDI files are supported for upload right now.")

        song_id = f"song-{uuid4().hex[:12]}"
        target_path = self.settings.uploads_dir / f"{song_id}{suffix}"
        target_path.write_bytes(content)
        resolved_title = (title or "").strip() or Path(file_name).stem.replace("-", " ").replace("_", " ").strip().title() or "Uploaded MIDI"
        record = self._build_processing_record(
            song_id=song_id,
            source_type="midi",
            youtube_url=None,
            title=resolved_title,
            artist_name="Local MIDI Upload",
            duration_seconds=0.0,
            thumbnail_url=None,
            source_file_name=file_name,
            source_file_path=str(target_path),
        )
        self.repository.save(record)
        return AnalyzeSongResponse(song_id=song_id, title=resolved_title, status=ProcessingState.processing)

    def process_song(self, song_id: str) -> None:
        record = self.repository.get(song_id)

        try:
            if record.source_type == "midi":
                self._process_midi_song(record)
                return

            self._mark(song_id, ProcessingStage.ingestion, 0.15, "Extracting YouTube metadata and audio source...")
            ingestion_result = self.ingestor.ingest(record.youtube_url)
            self.repository.update_processing(
                song_id,
                state=ProcessingState.processing.value,
                stage=ProcessingStage.ingestion.value,
                progress=0.24,
                message="Metadata extracted. Preparing analysis pipeline...",
                title=ingestion_result.title,
                artist_name=ingestion_result.artist_name,
                duration_seconds=ingestion_result.duration_seconds,
                thumbnail_url=ingestion_result.thumbnail_url,
                audio_mode=ingestion_result.audio_mode,
                source_mode="audio-extracted" if ingestion_result.source_audio_url else "metadata-only",
            )
            self._simulate_latency()

            self._mark(song_id, ProcessingStage.analysis, 0.38, "Estimating tempo, structure, and musical key...")
            analysis_result = self.tempo_estimator.estimate(ingestion_result)
            self.repository.update_processing(
                song_id,
                state=ProcessingState.processing.value,
                stage=ProcessingStage.analysis.value,
                progress=0.48,
                message=f"Detected {analysis_result.bpm} BPM in {analysis_result.key_signature}.",
            )
            self._simulate_latency()

            self._mark(song_id, ProcessingStage.transcription, 0.6, "Building canonical note-event graph...")
            source_notes = self.transcriber.transcribe(ingestion_result, analysis_result)
            self.repository.update_processing(
                song_id,
                state=ProcessingState.processing.value,
                stage=ProcessingStage.transcription.value,
                progress=0.7,
                message=f"Generated {len(source_notes)} normalized source notes.",
            )
            self._simulate_latency()

            self._mark(song_id, ProcessingStage.arrangement, 0.82, "Generating progressive piano arrangements...")
            arrangements = self.arranger.generate(source_notes, analysis_result)
            self.repository.update_processing(
                song_id,
                state=ProcessingState.processing.value,
                stage=ProcessingStage.arrangement.value,
                progress=0.9,
                message="Three arrangement levels are ready. Finalizing export...",
            )
            self._simulate_latency()

            self._mark(song_id, ProcessingStage.export, 0.96, "Packaging frontend playback payloads...")
            completed_record = self.exporter.build_song_record(
                song_id=song_id,
                youtube_url=record.youtube_url,
                ingestion_result=ingestion_result,
                analysis_result=analysis_result,
                processing_snapshot=ProcessingSnapshot(
                    state=ProcessingState.completed,
                    stage=ProcessingStage.completed,
                    progress=1.0,
                    message="Song analysis complete.",
                ),
                arrangements=arrangements,
                created_at=record.created_at,
                source_type="youtube",
                source_file_name=None,
            )
            self.repository.attach_rendered_song(completed_record)
        except Exception as exc:
            self.repository.update_processing(
                song_id,
                state=ProcessingState.failed.value,
                stage=ProcessingStage.failed.value,
                progress=1.0,
                message="Processing failed.",
                error_message=str(exc) or "Unknown processing error.",
            )
            raise ProcessingError(str(exc) or "Song processing failed.") from exc

    def list_songs(self) -> list[SongSummarySchema]:
        return [self.exporter.build_song_summary(record) for record in self.repository.list()]

    def get_song(self, song_id: str) -> SongDetailSchema:
        return self.exporter.build_song_detail(self.repository.get(song_id))

    def get_levels(self, song_id: str):
        return self.repository.get(song_id).levels

    def get_level(self, song_id: str, level: str):
        return self.repository.get_level(song_id, level)

    def get_status(self, song_id: str) -> SongStatusResponse:
        record = self.repository.get(song_id)
        return SongStatusResponse(song_id=record.song_id, title=record.metadata.title, status=record.status)

    def delete_song(self, song_id: str) -> dict[str, str | bool]:
        record = self.repository.get(song_id)

        if record.source_file_path:
            source_path = Path(record.source_file_path)
            if source_path.exists():
                source_path.unlink()

        if record.metadata.source_audio_url:
            audio_path = self.settings.audio_dir / Path(record.metadata.source_audio_url).name
            if audio_path.exists():
                audio_path.unlink()

        self.repository.delete(song_id)
        return {"songId": song_id, "deleted": True}

    def _process_midi_song(self, record: SongRecordSchema) -> None:
        if not record.source_file_path or not record.source_file_name:
            raise ProcessingError("Uploaded MIDI source file is missing.")

        self._mark(record.song_id, ProcessingStage.upload, 0.12, "Reading uploaded MIDI file...")
        parsed = self.midi_parser.parse(
            song_id=record.song_id,
            file_path=Path(record.source_file_path),
            original_file_name=record.source_file_name,
        )
        self.repository.update_processing(
            record.song_id,
            state=ProcessingState.processing.value,
            stage=ProcessingStage.parsing.value,
            progress=0.36,
            message=f"Parsed {len(parsed.source_notes)} symbolic notes from the MIDI file.",
            title=record.metadata.title,
            artist_name=parsed.ingestion_result.artist_name,
            duration_seconds=parsed.analysis_result.total_duration_seconds,
            audio_mode=parsed.ingestion_result.audio_mode,
            source_mode=parsed.analysis_result.analysis_mode,
        )
        self._simulate_latency()

        self._mark(record.song_id, ProcessingStage.arrangement, 0.7, "Creating accompaniment, simplified piano, and original MIDI lessons...")
        arrangements = self.midi_lesson_builder.generate(parsed.source_notes, parsed.analysis_result)
        self._simulate_latency()

        self._mark(record.song_id, ProcessingStage.export, 0.9, "Packaging MIDI lesson variants for the player...")
        exact_analysis = replace(parsed.analysis_result, section_markers=[])
        completed_record = self.exporter.build_song_record(
            song_id=record.song_id,
            youtube_url=None,
            ingestion_result=parsed.ingestion_result,
            analysis_result=exact_analysis,
            processing_snapshot=ProcessingSnapshot(
                state=ProcessingState.completed,
                stage=ProcessingStage.completed,
                progress=1.0,
                message="MIDI lesson variants are ready.",
            ),
            arrangements=arrangements,
            created_at=record.created_at,
            source_type="midi",
            source_file_name=record.source_file_name,
            title_override=record.metadata.title,
            intro_lead_in_seconds=0.0,
            normalize_arrangement_start=False,
        )
        completed_record.source_file_path = record.source_file_path
        self.repository.attach_rendered_song(completed_record)

    def _build_processing_record(
        self,
        *,
        song_id: str,
        source_type: str,
        youtube_url: str | None,
        title: str,
        artist_name: str,
        duration_seconds: float = 0.0,
        thumbnail_url: str | None = None,
        source_file_name: str | None = None,
        source_file_path: str | None = None,
    ) -> SongRecordSchema:
        now = datetime.now(UTC)
        return SongRecordSchema(
            song_id=song_id,
            youtube_url=youtube_url,
            source_type=source_type,
            source_file_name=source_file_name,
            source_file_path=source_file_path,
            metadata={
                "title": title,
                "artist_name": artist_name,
                "duration_seconds": duration_seconds,
                "source_type": source_type,
                "source_label": "MIDI Upload" if source_type == "midi" else "YouTube Beta",
                "original_file_name": source_file_name,
                "thumbnail_url": thumbnail_url,
                "audio_mode": "pending",
                "source_mode": "pending",
                "source_audio_url": None,
                "has_source_audio": False,
            },
            status={
                "state": ProcessingState.processing,
                "stage": ProcessingStage.queued,
                "progress": 0.02,
                "message": "Song queued for processing.",
                "error_message": None,
            },
            analysis=None,
            levels=[],
            arrangements={},
            created_at=now,
            updated_at=now,
        )

    def _mark(self, song_id: str, stage: ProcessingStage, progress: float, message: str) -> None:
        self.repository.update_processing(
            song_id,
            state=ProcessingState.processing.value,
            stage=stage.value,
            progress=progress,
            message=message,
        )

    def _simulate_latency(self) -> None:
        if self.settings.stage_latency_seconds > 0:
            sleep(self.settings.stage_latency_seconds)
