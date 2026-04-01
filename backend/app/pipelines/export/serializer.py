from __future__ import annotations

from datetime import UTC, datetime

from app.models.domain import AnalysisResult, ArrangementBlueprint, IngestionResult, ProcessingSnapshot, SectionDescriptor, SourceNoteEvent
from app.models.enums import HandAssignment
from app.schemas.song import (
    ArrangementDetailSchema,
    ArrangementSummarySchema,
    NoteEventSchema,
    ProcessingStatusSchema,
    SongAnalysisSchema,
    SongDetailSchema,
    SongMetadataSchema,
    SongRecordSchema,
    SongSectionMarkerSchema,
    SongSummarySchema,
)
from app.utils.music import average_velocity, choose_hand_for_pitch, max_polyphony, midi_to_note_name

INTRO_LEAD_IN_SECONDS = 5.0


class SongExporter:
    def build_song_record(
        self,
        song_id: str,
        youtube_url: str | None,
        ingestion_result: IngestionResult,
        analysis_result: AnalysisResult,
        processing_snapshot: ProcessingSnapshot,
        arrangements: dict[str, ArrangementBlueprint],
        created_at: datetime | None = None,
        source_type: str = "youtube",
        source_file_name: str | None = None,
        title_override: str | None = None,
        intro_lead_in_seconds: float = INTRO_LEAD_IN_SECONDS,
        normalize_arrangement_start: bool = True,
    ) -> SongRecordSchema:
        created = created_at or datetime.now(UTC)
        status = self._build_status(processing_snapshot)
        analysis = self._build_analysis(analysis_result)
        level_details = {
            key: self._build_arrangement_detail(
                arrangement,
                analysis_result.section_markers,
                intro_lead_in_seconds=intro_lead_in_seconds,
                normalize_arrangement_start=normalize_arrangement_start,
            )
            for key, arrangement in arrangements.items()
        }
        level_summaries = [self._build_summary(detail) for detail in level_details.values()]

        return SongRecordSchema(
            song_id=song_id,
            youtube_url=youtube_url,
            source_type=source_type,
            source_file_name=source_file_name,
            metadata=SongMetadataSchema(
                title=title_override or ingestion_result.title,
                artist_name=ingestion_result.artist_name,
                duration_seconds=analysis_result.total_duration_seconds,
                source_type=source_type,
                source_label="MIDI Upload" if source_type == "midi" else "YouTube Beta",
                original_file_name=source_file_name,
                thumbnail_url=ingestion_result.thumbnail_url,
                audio_mode=ingestion_result.audio_mode,
                source_mode=analysis_result.analysis_mode,
                source_audio_url=ingestion_result.source_audio_url,
                has_source_audio=bool(ingestion_result.source_audio_url),
            ),
            status=status,
            analysis=analysis,
            levels=level_summaries,
            created_at=created,
            updated_at=datetime.now(UTC),
            arrangements=level_details,
        )

    def build_song_detail(self, record: SongRecordSchema) -> SongDetailSchema:
        return SongDetailSchema(
            song_id=record.song_id,
            youtube_url=record.youtube_url,
            source_type=record.source_type,
            source_file_name=record.source_file_name,
            metadata=record.metadata,
            status=record.status,
            analysis=record.analysis,
            levels=record.levels,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    def build_song_summary(self, record: SongRecordSchema) -> SongSummarySchema:
        return SongSummarySchema(
            song_id=record.song_id,
            youtube_url=record.youtube_url,
            source_type=record.source_type,
            source_label=record.metadata.source_label,
            title=record.metadata.title,
            artist_name=record.metadata.artist_name,
            status=record.status,
            duration_seconds=record.metadata.duration_seconds,
            thumbnail_url=record.metadata.thumbnail_url,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    def _build_status(self, snapshot: ProcessingSnapshot) -> ProcessingStatusSchema:
        return ProcessingStatusSchema(
            state=snapshot.state,
            stage=snapshot.stage,
            progress=snapshot.progress,
            message=snapshot.message,
            error_message=snapshot.error_message,
        )

    def _build_analysis(self, analysis_result: AnalysisResult) -> SongAnalysisSchema:
        return SongAnalysisSchema(
            bpm=analysis_result.bpm,
            key_signature=analysis_result.key_signature,
            tonic=analysis_result.tonic,
            mode=analysis_result.mode,
            time_signature=analysis_result.time_signature,
            total_bars=analysis_result.total_bars,
            total_duration_seconds=analysis_result.total_duration_seconds,
            analysis_mode=analysis_result.analysis_mode,
            section_markers=[self._build_section(section) for section in analysis_result.section_markers],
        )

    def _build_section(self, section: SectionDescriptor) -> SongSectionMarkerSchema:
        return SongSectionMarkerSchema(
            label=section.label,
            start_seconds=section.start_seconds,
            color=section.color,
        )

    def _build_arrangement_detail(
        self,
        arrangement: ArrangementBlueprint,
        section_markers: list[SectionDescriptor],
        *,
        intro_lead_in_seconds: float,
        normalize_arrangement_start: bool,
    ) -> ArrangementDetailSchema:
        arrangement_start = min((note.start for note in arrangement.notes), default=0.0) if normalize_arrangement_start else 0.0
        notes = [
            self._build_note(
                index,
                note,
                arrangement.accent_color,
                intro_offset=intro_lead_in_seconds,
                source_offset=arrangement_start,
            )
            for index, note in enumerate(arrangement.notes)
        ]
        max_duration = max(
            ((note.start - arrangement_start) + note.duration + intro_lead_in_seconds for note in arrangement.notes),
            default=0.0,
        )
        return ArrangementDetailSchema(
            level=arrangement.level,
            label=arrangement.label,
            difficulty=arrangement.difficulty,
            description=arrangement.description,
            note_count=len(notes),
            duration_seconds=round(max_duration, 3),
            max_polyphony=max_polyphony(arrangement.notes),
            average_velocity=round(average_velocity(arrangement.notes), 3),
            accent_color=arrangement.accent_color,
            notes=notes,
            section_markers=[
                SongSectionMarkerSchema(
                    label=marker.label,
                    start_seconds=round(max(0.0, marker.start_seconds - arrangement_start) + intro_lead_in_seconds, 3),
                    color=marker.color,
                )
                for marker in section_markers
            ],
        )

    def _build_summary(self, arrangement: ArrangementDetailSchema) -> ArrangementSummarySchema:
        return ArrangementSummarySchema(**arrangement.model_dump(exclude={"notes", "section_markers"}))

    def _build_note(
        self,
        index: int,
        note: SourceNoteEvent,
        accent_color: str,
        *,
        intro_offset: float = 0.0,
        source_offset: float = 0.0,
    ) -> NoteEventSchema:
        hand = note.hand_hint or choose_hand_for_pitch(note.pitch)
        if not isinstance(hand, HandAssignment):
            hand = HandAssignment(str(hand))
        return NoteEventSchema(
            id=f"{note.group_id}-{index:04d}",
            pitch=note.pitch,
            note_name=midi_to_note_name(note.pitch),
            start=round((note.start - source_offset) + intro_offset, 4),
            duration=round(note.duration, 4),
            velocity=round(note.velocity, 3),
            hand=hand,
            lane=note.lane or note.pitch,
            role=note.role,
            color=self._note_color(hand=hand, accent_color=accent_color),
        )

    def _note_color(self, hand: HandAssignment, accent_color: str) -> str:
        return "#38bdf8" if hand == HandAssignment.left else accent_color
