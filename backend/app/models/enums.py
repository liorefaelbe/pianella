from __future__ import annotations

from enum import Enum


class ProcessingState(str, Enum):
    processing = "processing"
    completed = "completed"
    failed = "failed"


class ProcessingStage(str, Enum):
    queued = "queued"
    upload = "upload"
    ingestion = "ingestion"
    parsing = "parsing"
    analysis = "analysis"
    transcription = "transcription"
    arrangement = "arrangement"
    export = "export"
    completed = "completed"
    failed = "failed"


class ArrangementLevel(str, Enum):
    level_1 = "level1"
    level_2 = "level2"
    level_3 = "level3"


class HandAssignment(str, Enum):
    left = "left"
    right = "right"


class SourceNoteRole(str, Enum):
    melody = "melody"
    harmony = "harmony"
    bass = "bass"
    texture = "texture"
    accent = "accent"
