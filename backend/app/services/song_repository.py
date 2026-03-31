from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from threading import RLock

from app.core.exceptions import NotFoundError
from app.schemas.song import ArrangementDetailSchema, SongRecordSchema


class SongRepository:
    def __init__(self, songs_dir: Path) -> None:
        self.songs_dir = songs_dir
        self.songs_dir.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()

    def save(self, record: SongRecordSchema) -> SongRecordSchema:
        with self._lock:
            target = self.songs_dir / f"{record.song_id}.json"
            target.write_text(record.model_dump_json(by_alias=True, indent=2), encoding="utf-8")
        return record

    def get(self, song_id: str) -> SongRecordSchema:
        target = self.songs_dir / f"{song_id}.json"
        if not target.exists():
            raise NotFoundError(f"Song '{song_id}' was not found.")
        return SongRecordSchema.model_validate_json(target.read_text(encoding="utf-8"))

    def list(self) -> list[SongRecordSchema]:
        records = [
            SongRecordSchema.model_validate_json(path.read_text(encoding="utf-8"))
            for path in self.songs_dir.glob("*.json")
        ]
        return sorted(records, key=lambda record: record.updated_at, reverse=True)

    def update_processing(
        self,
        song_id: str,
        *,
        state: str,
        stage: str,
        progress: float,
        message: str,
        error_message: str | None = None,
        title: str | None = None,
        artist_name: str | None = None,
        duration_seconds: float | None = None,
        thumbnail_url: str | None = None,
        audio_mode: str | None = None,
        source_mode: str | None = None,
    ) -> SongRecordSchema:
        with self._lock:
            record = self.get(song_id)
            record.status.state = state
            record.status.stage = stage
            record.status.progress = progress
            record.status.message = message
            record.status.error_message = error_message
            record.updated_at = datetime.now(UTC)
            if title is not None:
                record.metadata.title = title
            if artist_name is not None:
                record.metadata.artist_name = artist_name
            if duration_seconds is not None:
                record.metadata.duration_seconds = duration_seconds
            if thumbnail_url is not None:
                record.metadata.thumbnail_url = thumbnail_url
            if audio_mode is not None:
                record.metadata.audio_mode = audio_mode
            if source_mode is not None:
                record.metadata.source_mode = source_mode
            self.save(record)
            return record

    def attach_rendered_song(self, record: SongRecordSchema) -> SongRecordSchema:
        with self._lock:
            record.updated_at = datetime.now(UTC)
            self.save(record)
            return record

    def get_level(self, song_id: str, level: str) -> ArrangementDetailSchema:
        record = self.get(song_id)
        arrangement = record.arrangements.get(level)
        if arrangement is None:
            raise NotFoundError(f"Arrangement level '{level}' was not found for song '{song_id}'.")
        return arrangement

    def delete(self, song_id: str) -> None:
        with self._lock:
            target = self.songs_dir / f"{song_id}.json"
            if not target.exists():
                raise NotFoundError(f"Song '{song_id}' was not found.")
            target.unlink()
