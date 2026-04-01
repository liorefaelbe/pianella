from __future__ import annotations

from dataclasses import dataclass, field

from app.models.enums import ArrangementLevel, HandAssignment, ProcessingStage, ProcessingState, SourceNoteRole


@dataclass(slots=True)
class IngestionResult:
    youtube_url: str
    video_id: str
    canonical_url: str
    title: str
    artist_name: str
    duration_seconds: float
    thumbnail_url: str | None
    audio_mode: str
    audio_file_path: str | None = None
    source_audio_url: str | None = None
    source_metadata: dict[str, str | float | int | bool | None] = field(default_factory=dict)


@dataclass(slots=True)
class ParsedSongMaterial:
    ingestion_result: IngestionResult
    analysis_result: AnalysisResult
    source_notes: list["SourceNoteEvent"]


@dataclass(slots=True)
class SectionDescriptor:
    label: str
    start_seconds: float
    color: str


@dataclass(slots=True)
class AnalysisResult:
    bpm: int
    key_signature: str
    tonic: str
    mode: str
    time_signature: str
    total_bars: int
    total_duration_seconds: float
    section_markers: list[SectionDescriptor]
    analysis_mode: str = "deterministic-mock-analysis"
    beat_times: list[float] = field(default_factory=list)
    bar_markers: list[float] = field(default_factory=list)


@dataclass(slots=True)
class SourceNoteEvent:
    pitch: int
    start: float
    duration: float
    velocity: float
    role: SourceNoteRole
    hand_hint: HandAssignment | None
    phrase: str
    group_id: str
    confidence: float = 0.85
    lane: int | None = None
    track_index: int | None = None
    track_name: str | None = None
    channel: int | None = None


@dataclass(slots=True)
class ArrangementBlueprint:
    level: ArrangementLevel
    label: str
    difficulty: str
    description: str
    accent_color: str
    notes: list[SourceNoteEvent]


@dataclass(slots=True)
class ProcessingSnapshot:
    state: ProcessingState
    stage: ProcessingStage
    progress: float
    message: str
    error_message: str | None = None
