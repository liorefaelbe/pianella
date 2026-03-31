from __future__ import annotations

from datetime import datetime
from urllib.parse import parse_qs, urlparse

from pydantic import Field, field_validator

from app.models.enums import ArrangementLevel, HandAssignment, ProcessingStage, ProcessingState, SourceNoteRole
from app.schemas.base import ApiModel


class AnalyzeSongRequest(ApiModel):
    youtube_url: str = Field(min_length=10, max_length=512)

    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, value: str) -> str:
        parsed = urlparse(value)
        hostname = (parsed.hostname or "").lower()
        allowed_hosts = {
            "youtu.be",
            "www.youtu.be",
            "youtube.com",
            "www.youtube.com",
            "m.youtube.com",
            "music.youtube.com",
        }
        if hostname not in allowed_hosts:
            raise ValueError("Please enter a valid YouTube URL.")

        if "youtu.be" in hostname and parsed.path.strip("/"):
            return value

        if "shorts" in parsed.path and parsed.path.strip("/"):
            return value

        query = parse_qs(parsed.query)
        if query.get("v"):
            return value

        raise ValueError("Please enter a valid YouTube watch or share URL.")


class AnalyzeSongResponse(ApiModel):
    song_id: str
    title: str
    status: ProcessingState


class ProcessingStatusSchema(ApiModel):
    state: ProcessingState
    stage: ProcessingStage
    progress: float
    message: str
    error_message: str | None = None


class SongSectionMarkerSchema(ApiModel):
    label: str
    start_seconds: float
    color: str


class SongAnalysisSchema(ApiModel):
    bpm: int
    key_signature: str
    tonic: str
    mode: str
    time_signature: str
    total_bars: int
    total_duration_seconds: float
    analysis_mode: str = "deterministic-mock-analysis"
    section_markers: list[SongSectionMarkerSchema] = Field(default_factory=list)


class SongMetadataSchema(ApiModel):
    title: str
    artist_name: str
    duration_seconds: float
    source_type: str = "youtube"
    source_label: str = "YouTube Beta"
    original_file_name: str | None = None
    thumbnail_url: str | None = None
    audio_mode: str
    source_mode: str
    source_audio_url: str | None = None
    has_source_audio: bool = False


class NoteEventSchema(ApiModel):
    id: str
    pitch: int
    note_name: str
    start: float
    duration: float
    velocity: float
    hand: HandAssignment
    lane: int
    role: SourceNoteRole
    color: str


class ArrangementSummarySchema(ApiModel):
    level: ArrangementLevel
    label: str
    difficulty: str
    description: str
    note_count: int
    duration_seconds: float
    max_polyphony: int
    average_velocity: float
    accent_color: str


class ArrangementDetailSchema(ArrangementSummarySchema):
    notes: list[NoteEventSchema] = Field(default_factory=list)
    section_markers: list[SongSectionMarkerSchema] = Field(default_factory=list)


class SongSummarySchema(ApiModel):
    song_id: str
    youtube_url: str | None = None
    source_type: str = "youtube"
    source_label: str = "YouTube Beta"
    title: str
    artist_name: str
    status: ProcessingStatusSchema
    duration_seconds: float
    thumbnail_url: str | None = None
    created_at: datetime
    updated_at: datetime


class SongDetailSchema(ApiModel):
    song_id: str
    youtube_url: str | None = None
    source_type: str = "youtube"
    source_file_name: str | None = None
    metadata: SongMetadataSchema
    status: ProcessingStatusSchema
    analysis: SongAnalysisSchema | None = None
    levels: list[ArrangementSummarySchema] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class SongRecordSchema(SongDetailSchema):
    source_file_path: str | None = None
    arrangements: dict[str, ArrangementDetailSchema] = Field(default_factory=dict)


class SongStatusResponse(ApiModel):
    song_id: str
    title: str
    status: ProcessingStatusSchema
