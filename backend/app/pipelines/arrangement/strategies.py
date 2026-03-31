from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.models.domain import AnalysisResult, ArrangementBlueprint, SectionDescriptor, SourceNoteEvent
from app.models.enums import ArrangementLevel, HandAssignment, SourceNoteRole
from app.utils.music import clamp, quantize

ACCOMPANIMENT_ROLES = {SourceNoteRole.bass, SourceNoteRole.harmony, SourceNoteRole.texture}
MELODY_ROLES = {SourceNoteRole.melody, SourceNoteRole.accent}


@dataclass(slots=True)
class HarmonicFrame:
    token: str
    start: float
    duration: float
    phrase: str
    root_pitch_class: int
    bass_pitch: int
    pitch_classes: tuple[int, ...]
    confidence: float


class ArrangementEngine:
    def generate(
        self,
        source_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> dict[str, ArrangementBlueprint]:
        ordered_notes = sorted(source_notes, key=lambda note: (note.start, note.pitch, note.duration))
        harmonic_frames = self._build_harmonic_frames(ordered_notes, analysis_result)
        melody_notes = self._extract_melody_notes(ordered_notes)
        embellishment_notes = self._select_embellishments(ordered_notes, melody_notes, analysis_result)

        return {
            ArrangementLevel.level_1.value: self._build_level_1(harmonic_frames),
            ArrangementLevel.level_2.value: self._build_level_2(harmonic_frames, melody_notes, analysis_result),
            ArrangementLevel.level_3.value: self._build_level_3(
                harmonic_frames,
                melody_notes,
                embellishment_notes,
                analysis_result,
            ),
        }

    def _build_level_1(self, harmonic_frames: list[HarmonicFrame]) -> ArrangementBlueprint:
        notes: list[SourceNoteEvent] = []
        for frame_index, frame in enumerate(harmonic_frames):
            voicing = self._left_hand_block_voicing(frame)
            for pitch_index, pitch in enumerate(voicing):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(frame.start, 4),
                        duration=round(max(0.28, frame.duration * 0.92), 4),
                        velocity=round(clamp(0.38 + (pitch_index * 0.05), 0.34, 0.54), 3),
                        role=SourceNoteRole.bass if pitch_index == 0 else SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=frame.phrase,
                        group_id=f"{frame.token}-lvl1-{frame_index:03d}",
                        confidence=frame.confidence,
                        lane=pitch,
                    )
                )

        return ArrangementBlueprint(
            level=ArrangementLevel.level_1,
            label="Level 1",
            difficulty="Left-hand chords only",
            description="Only the harmonic foundation in the left hand, with clean block chords and no added fills.",
            accent_color="#8b5cf6",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_level_2(
        self,
        harmonic_frames: list[HarmonicFrame],
        melody_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> ArrangementBlueprint:
        notes: list[SourceNoteEvent] = []
        for frame_index, frame in enumerate(harmonic_frames):
            voicing = self._left_hand_block_voicing(frame)
            overlap_with_melody = self._has_melody_overlap(melody_notes, frame.start, frame.start + frame.duration)
            attenuation = 0.82 if overlap_with_melody else 1.0
            for pitch_index, pitch in enumerate(voicing):
                base_velocity = 0.36 + (pitch_index * 0.045)
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(frame.start, 4),
                        duration=round(max(0.24, frame.duration * 0.9), 4),
                        velocity=round(clamp(base_velocity * attenuation, 0.28, 0.5), 3),
                        role=SourceNoteRole.bass if pitch_index == 0 else SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=frame.phrase,
                        group_id=f"{frame.token}-lvl2-left-{frame_index:03d}",
                        confidence=frame.confidence,
                        lane=pitch,
                    )
                )

        notes.extend(self._clone_melody(melody_notes, suffix="lvl2", velocity_boost=0.06))

        return ArrangementBlueprint(
            level=ArrangementLevel.level_2,
            label="Level 2",
            difficulty="Clean two-hand score",
            description="Adds the real right-hand solo on top of softer left-hand chords, without decorative additions.",
            accent_color="#c084fc",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_level_3(
        self,
        harmonic_frames: list[HarmonicFrame],
        melody_notes: list[SourceNoteEvent],
        embellishment_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> ArrangementBlueprint:
        beat_seconds = self._beat_seconds(analysis_result)
        notes: list[SourceNoteEvent] = []

        for frame_index, frame in enumerate(harmonic_frames):
            root_pitch, upper_pitches = self._left_hand_styled_voicing(frame)
            overlap_with_melody = self._has_melody_overlap(melody_notes, frame.start, frame.start + frame.duration)
            attenuation = 0.76 if overlap_with_melody else 1.0
            bass_duration = max(0.22, min(frame.duration * 0.52, beat_seconds * 1.05))
            chord_start = frame.start + min(beat_seconds * 0.4, frame.duration * 0.24)
            chord_duration = max(0.2, frame.duration - (chord_start - frame.start))

            notes.append(
                SourceNoteEvent(
                    pitch=root_pitch,
                    start=round(frame.start, 4),
                    duration=round(bass_duration, 4),
                    velocity=round(clamp(0.42 * attenuation, 0.28, 0.46), 3),
                    role=SourceNoteRole.bass,
                    hand_hint=HandAssignment.left,
                    phrase=frame.phrase,
                    group_id=f"{frame.token}-lvl3-bass-{frame_index:03d}",
                    confidence=frame.confidence,
                    lane=root_pitch,
                )
            )

            for upper_index, pitch in enumerate(upper_pitches):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(chord_start, 4),
                        duration=round(chord_duration * 0.9, 4),
                        velocity=round(clamp((0.32 + (upper_index * 0.04)) * attenuation, 0.24, 0.42), 3),
                        role=SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=frame.phrase,
                        group_id=f"{frame.token}-lvl3-chord-{frame_index:03d}",
                        confidence=frame.confidence,
                        lane=pitch,
                    )
                )

            if frame.duration >= beat_seconds * 1.75:
                secondary_bass = self._fit_pitch_class(
                    (frame.root_pitch_class + 7) % 12,
                    lower=34,
                    upper=46,
                    target=root_pitch + 5,
                )
                if secondary_bass != root_pitch:
                    notes.append(
                        SourceNoteEvent(
                            pitch=secondary_bass,
                            start=round(frame.start + (frame.duration * 0.58), 4),
                            duration=round(max(0.18, bass_duration * 0.7), 4),
                            velocity=round(clamp(0.32 * attenuation, 0.24, 0.36), 3),
                            role=SourceNoteRole.bass,
                            hand_hint=HandAssignment.left,
                            phrase=frame.phrase,
                            group_id=f"{frame.token}-lvl3-walk-{frame_index:03d}",
                            confidence=frame.confidence,
                            lane=secondary_bass,
                        )
                    )

        notes.extend(self._clone_melody(melody_notes, suffix="lvl3", velocity_boost=0.08))
        notes.extend(embellishment_notes)

        return ArrangementBlueprint(
            level=ArrangementLevel.level_3,
            label="Level 3",
            difficulty="Styled intermediate",
            description="Keeps the original melody intact, adds gentle motion to the left hand, and introduces a few tasteful right-hand fills.",
            accent_color="#f472b6",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_harmonic_frames(
        self,
        source_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[HarmonicFrame]:
        if not source_notes:
            return []

        accompaniment_notes = [note for note in source_notes if note.role in ACCOMPANIMENT_ROLES]
        note_pool = accompaniment_notes or source_notes
        beat_seconds = self._beat_seconds(analysis_result)
        frames: list[HarmonicFrame] = []

        for bar_index, (bar_start, bar_end) in enumerate(self._bar_spans(analysis_result)):
            for segment_index, (segment_start, segment_end) in enumerate(
                self._subdivide_bar(bar_start, bar_end, beat_seconds)
            ):
                frame_notes = self._notes_in_window(note_pool, segment_start, segment_end)
                if accompaniment_notes:
                    frame_notes = [note for note in frame_notes if note.role in ACCOMPANIMENT_ROLES] or frame_notes
                if not frame_notes:
                    frame_notes = self._notes_in_window(source_notes, segment_start, segment_end)
                if not frame_notes:
                    continue

                bass_pitch = self._select_bass_pitch(frame_notes)
                pitch_classes = self._ordered_pitch_classes(frame_notes, bass_pitch % 12)
                phrase = self._dominant_phrase(frame_notes) or self._phrase_for_time(
                    segment_start,
                    analysis_result.section_markers,
                )
                confidence = sum(note.confidence for note in frame_notes) / len(frame_notes)

                frames.append(
                    HarmonicFrame(
                        token=f"bar-{bar_index:03d}-seg-{segment_index:02d}",
                        start=round(segment_start, 4),
                        duration=round(max(0.24, segment_end - segment_start), 4),
                        phrase=phrase,
                        root_pitch_class=bass_pitch % 12,
                        bass_pitch=bass_pitch,
                        pitch_classes=pitch_classes,
                        confidence=round(clamp(confidence, 0.45, 0.99), 3),
                    )
                )

        return self._merge_harmonic_frames(frames)

    def _extract_melody_notes(self, source_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        candidates = [note for note in source_notes if note.role in MELODY_ROLES]
        if not candidates:
            candidates = self._derive_top_voice(source_notes)
        if not candidates:
            return []

        clustered: list[list[SourceNoteEvent]] = []
        onset_window = 0.08
        for note in sorted(candidates, key=lambda item: (item.start, -item.pitch, item.duration)):
            if clustered and abs(note.start - clustered[-1][-1].start) <= onset_window:
                clustered[-1].append(note)
            else:
                clustered.append([note])

        melody: list[SourceNoteEvent] = []
        for index, cluster in enumerate(clustered):
            lead = max(cluster, key=lambda note: (note.pitch, note.velocity, note.duration))
            melody.append(
                SourceNoteEvent(
                    pitch=lead.pitch,
                    start=round(quantize(lead.start, 0.01), 4),
                    duration=round(max(0.12, lead.duration), 4),
                    velocity=round(clamp(max(lead.velocity, 0.72), 0.68, 0.96), 3),
                    role=SourceNoteRole.accent if lead.duration < 0.22 else SourceNoteRole.melody,
                    hand_hint=HandAssignment.right,
                    phrase=lead.phrase,
                    group_id=f"{lead.group_id}-melody-{index:03d}",
                    confidence=lead.confidence,
                    lane=lead.pitch,
                )
            )

        merged: list[SourceNoteEvent] = []
        for note in melody:
            if (
                merged
                and note.pitch == merged[-1].pitch
                and note.start <= merged[-1].start + merged[-1].duration + 0.06
            ):
                previous = merged[-1]
                merged[-1] = SourceNoteEvent(
                    pitch=previous.pitch,
                    start=previous.start,
                    duration=round(max(previous.start + previous.duration, note.start + note.duration) - previous.start, 4),
                    velocity=max(previous.velocity, note.velocity),
                    role=SourceNoteRole.melody,
                    hand_hint=HandAssignment.right,
                    phrase=previous.phrase,
                    group_id=previous.group_id,
                    confidence=max(previous.confidence, note.confidence),
                    lane=previous.pitch,
                )
            else:
                merged.append(note)

        return merged

    def _select_embellishments(
        self,
        source_notes: list[SourceNoteEvent],
        melody_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        beat_seconds = self._beat_seconds(analysis_result)
        candidates = [
            note
            for note in source_notes
            if note.role in {SourceNoteRole.texture, SourceNoteRole.accent}
            and note.pitch >= 60
        ]
        selected: list[SourceNoteEvent] = []
        last_added_time = -999.0

        for index, note in enumerate(sorted(candidates, key=lambda item: (item.start, item.pitch))):
            if note.start - last_added_time < beat_seconds * 0.7:
                continue
            if note.duration > beat_seconds * 0.95:
                continue
            if self._has_melody_overlap(melody_notes, note.start - 0.05, note.start + note.duration + 0.05):
                continue

            selected.append(
                SourceNoteEvent(
                    pitch=note.pitch,
                    start=round(note.start, 4),
                    duration=round(max(0.12, min(note.duration, beat_seconds * 0.8)), 4),
                    velocity=round(clamp(note.velocity * 0.88, 0.54, 0.72), 3),
                    role=SourceNoteRole.accent,
                    hand_hint=HandAssignment.right,
                    phrase=note.phrase,
                    group_id=f"{note.group_id}-style-{index:03d}",
                    confidence=note.confidence,
                    lane=note.pitch,
                )
            )
            last_added_time = note.start

        return selected

    def _clone_melody(
        self,
        melody_notes: list[SourceNoteEvent],
        *,
        suffix: str,
        velocity_boost: float,
    ) -> list[SourceNoteEvent]:
        return [
            SourceNoteEvent(
                pitch=note.pitch,
                start=note.start,
                duration=note.duration,
                velocity=round(clamp(note.velocity + velocity_boost, 0.72, 0.98), 3),
                role=note.role,
                hand_hint=HandAssignment.right,
                phrase=note.phrase,
                group_id=f"{note.group_id}-{suffix}",
                confidence=note.confidence,
                lane=note.lane,
            )
            for note in melody_notes
        ]

    def _derive_top_voice(self, source_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        if not source_notes:
            return []

        grouped: list[list[SourceNoteEvent]] = []
        for note in sorted(source_notes, key=lambda item: (item.start, -item.pitch, item.duration)):
            if grouped and abs(note.start - grouped[-1][-1].start) <= 0.08:
                grouped[-1].append(note)
            else:
                grouped.append([note])

        return [max(group, key=lambda note: (note.pitch, note.duration, note.velocity)) for group in grouped]

    def _bar_spans(self, analysis_result: AnalysisResult) -> list[tuple[float, float]]:
        markers = list(analysis_result.bar_markers)
        if len(markers) >= 2:
            return [(markers[index], markers[index + 1]) for index in range(len(markers) - 1)]

        total_duration = analysis_result.total_duration_seconds
        seconds_per_bar = self._seconds_per_bar(analysis_result)
        spans: list[tuple[float, float]] = []
        cursor = 0.0
        while cursor < total_duration - 1e-6:
            next_cursor = min(total_duration, cursor + seconds_per_bar)
            spans.append((round(cursor, 4), round(next_cursor, 4)))
            cursor = next_cursor
        return spans

    def _subdivide_bar(
        self,
        start: float,
        end: float,
        beat_seconds: float,
    ) -> list[tuple[float, float]]:
        duration = end - start
        if duration >= beat_seconds * 3.25:
            midpoint = start + (duration / 2)
            return [(start, midpoint), (midpoint, end)]
        return [(start, end)]

    def _notes_in_window(
        self,
        notes: list[SourceNoteEvent],
        start: float,
        end: float,
    ) -> list[SourceNoteEvent]:
        return [
            note
            for note in notes
            if note.start < end - 0.02 and (note.start + note.duration) > start + 0.02
        ]

    def _select_bass_pitch(self, notes: list[SourceNoteEvent]) -> int:
        bass_notes = [note for note in notes if note.role == SourceNoteRole.bass]
        source = bass_notes or notes
        return min(source, key=lambda note: (note.pitch, note.start)).pitch

    def _ordered_pitch_classes(
        self,
        notes: list[SourceNoteEvent],
        root_pitch_class: int,
    ) -> tuple[int, ...]:
        unique_pitch_classes = sorted({note.pitch % 12 for note in notes})
        if root_pitch_class not in unique_pitch_classes:
            unique_pitch_classes.insert(0, root_pitch_class)
        ordered = [root_pitch_class]
        ordered.extend(
            sorted(
                (pitch_class for pitch_class in unique_pitch_classes if pitch_class != root_pitch_class),
                key=lambda pitch_class: ((pitch_class - root_pitch_class) % 12 or 12),
            )
        )
        return tuple(ordered[:4])

    def _dominant_phrase(self, notes: list[SourceNoteEvent]) -> str:
        if not notes:
            return ""
        counts = Counter(note.phrase for note in notes if note.phrase)
        return counts.most_common(1)[0][0] if counts else ""

    def _phrase_for_time(self, timestamp: float, sections: list[SectionDescriptor]) -> str:
        current_label = sections[0].label if sections else "Song"
        for section in sections:
            if timestamp >= section.start_seconds:
                current_label = section.label
            else:
                break
        return current_label

    def _merge_harmonic_frames(self, frames: list[HarmonicFrame]) -> list[HarmonicFrame]:
        if not frames:
            return []

        merged = [frames[0]]
        for frame in frames[1:]:
            previous = merged[-1]
            if (
                previous.root_pitch_class == frame.root_pitch_class
                and previous.pitch_classes == frame.pitch_classes
                and abs((previous.start + previous.duration) - frame.start) <= 0.08
            ):
                merged[-1] = HarmonicFrame(
                    token=previous.token,
                    start=previous.start,
                    duration=round((frame.start + frame.duration) - previous.start, 4),
                    phrase=previous.phrase,
                    root_pitch_class=previous.root_pitch_class,
                    bass_pitch=previous.bass_pitch,
                    pitch_classes=previous.pitch_classes,
                    confidence=round(max(previous.confidence, frame.confidence), 3),
                )
            else:
                merged.append(frame)
        return merged

    def _left_hand_block_voicing(self, frame: HarmonicFrame) -> list[int]:
        root_pitch = self._fit_pitch_class(frame.root_pitch_class, lower=34, upper=44, target=40)
        upper_pitch_classes = [pitch_class for pitch_class in frame.pitch_classes if pitch_class != frame.root_pitch_class]
        if not upper_pitch_classes:
            upper_pitch_classes = [frame.root_pitch_class]

        upper_notes = []
        for index, pitch_class in enumerate(upper_pitch_classes[:2]):
            pitch = self._fit_pitch_class(
                pitch_class,
                lower=46,
                upper=58,
                target=50 + (index * 4),
            )
            if pitch <= root_pitch:
                pitch += 12
            upper_notes.append(pitch)

        return self._dedupe_sorted([root_pitch, *upper_notes])

    def _left_hand_styled_voicing(self, frame: HarmonicFrame) -> tuple[int, list[int]]:
        root_pitch = self._fit_pitch_class(frame.root_pitch_class, lower=33, upper=43, target=38)
        upper_pitch_classes = [pitch_class for pitch_class in frame.pitch_classes if pitch_class != frame.root_pitch_class]
        if not upper_pitch_classes:
            upper_pitch_classes = [frame.root_pitch_class]

        upper_notes = []
        for index, pitch_class in enumerate(upper_pitch_classes[:2]):
            pitch = self._fit_pitch_class(
                pitch_class,
                lower=48,
                upper=60,
                target=52 + (index * 4),
            )
            if pitch <= root_pitch:
                pitch += 12
            upper_notes.append(pitch)

        return root_pitch, self._dedupe_sorted(upper_notes)

    def _fit_pitch_class(
        self,
        pitch_class: int,
        *,
        lower: int,
        upper: int,
        target: int,
    ) -> int:
        candidates = [pitch for pitch in range(lower, upper + 1) if pitch % 12 == pitch_class]
        if not candidates:
            return target
        return min(candidates, key=lambda pitch: (abs(pitch - target), pitch))

    def _dedupe_sorted(self, values: list[int]) -> list[int]:
        return sorted(set(values))

    def _has_melody_overlap(
        self,
        melody_notes: list[SourceNoteEvent],
        start: float,
        end: float,
    ) -> bool:
        return any(note.start < end and (note.start + note.duration) > start for note in melody_notes)

    def _beat_seconds(self, analysis_result: AnalysisResult) -> float:
        return 60.0 / max(1, analysis_result.bpm)

    def _seconds_per_bar(self, analysis_result: AnalysisResult) -> float:
        numerator = 4
        signature = (analysis_result.time_signature or "4/4").split("/", maxsplit=1)
        if signature and signature[0].isdigit():
            numerator = max(1, int(signature[0]))
        return self._beat_seconds(analysis_result) * numerator
