from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from app.models.domain import AnalysisResult, ArrangementBlueprint, SectionDescriptor, SourceNoteEvent
from app.models.enums import ArrangementLevel, HandAssignment, SourceNoteRole
from app.utils.music import clamp

ACCOMPANIMENT_ROLES = {SourceNoteRole.bass, SourceNoteRole.harmony, SourceNoteRole.texture}
MELODY_ROLES = {SourceNoteRole.melody, SourceNoteRole.accent}


@dataclass(slots=True)
class HarmonicBlock:
    token: str
    start: float
    duration: float
    phrase: str
    bass_pitch: int
    chord_pitches: tuple[int, ...]
    confidence: float


class ArrangementEngine:
    def generate(
        self,
        source_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> dict[str, ArrangementBlueprint]:
        ordered_notes = sorted(source_notes, key=lambda note: (note.start, note.pitch, note.duration))
        harmonic_blocks = self._build_harmonic_blocks(ordered_notes, analysis_result)
        melody_notes = self._extract_melody_notes(ordered_notes)

        return {
            ArrangementLevel.level_1.value: self._build_level_1(harmonic_blocks),
            ArrangementLevel.level_2.value: self._build_level_2(harmonic_blocks, melody_notes),
            ArrangementLevel.level_3.value: self._build_level_3(harmonic_blocks, melody_notes, analysis_result),
        }

    def _build_level_1(self, harmonic_blocks: list[HarmonicBlock]) -> ArrangementBlueprint:
        notes: list[SourceNoteEvent] = []
        for block_index, block in enumerate(harmonic_blocks):
            voicing = self._left_hand_block_voicing(block)
            for pitch_index, pitch in enumerate(voicing):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(block.start, 4),
                        duration=round(max(0.24, block.duration * 0.95), 4),
                        velocity=round(clamp(0.33 + (pitch_index * 0.045), 0.28, 0.48), 3),
                        role=SourceNoteRole.bass if pitch_index == 0 else SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=block.phrase,
                        group_id=f"{block.token}-lvl1-{block_index:03d}",
                        confidence=block.confidence,
                        lane=pitch,
                    )
                )

        return ArrangementBlueprint(
            level=ArrangementLevel.level_1,
            label="Level 1",
            difficulty="Left-hand harmony",
            description="Simple sustained left-hand accompaniment, using only the song's core harmony.",
            accent_color="#8b5cf6",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_level_2(
        self,
        harmonic_blocks: list[HarmonicBlock],
        melody_notes: list[SourceNoteEvent],
    ) -> ArrangementBlueprint:
        notes: list[SourceNoteEvent] = []
        for block_index, block in enumerate(harmonic_blocks):
            voicing = self._left_hand_block_voicing(block)
            overlap_with_melody = self._has_melody_overlap(melody_notes, block.start, block.start + block.duration)
            attenuation = 0.78 if overlap_with_melody else 1.0
            for pitch_index, pitch in enumerate(voicing):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(block.start, 4),
                        duration=round(max(0.22, block.duration * 0.94), 4),
                        velocity=round(clamp((0.29 + (pitch_index * 0.04)) * attenuation, 0.22, 0.42), 3),
                        role=SourceNoteRole.bass if pitch_index == 0 else SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=block.phrase,
                        group_id=f"{block.token}-lvl2-left-{block_index:03d}",
                        confidence=block.confidence,
                        lane=pitch,
                    )
                )

        notes.extend(self._clone_melody(melody_notes, suffix="lvl2", velocity_boost=0.01))

        return ArrangementBlueprint(
            level=ArrangementLevel.level_2,
            label="Level 2",
            difficulty="Melody plus accompaniment",
            description="Adds the right-hand melody while keeping the accompaniment soft and rhythmically stable.",
            accent_color="#c084fc",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_level_3(
        self,
        harmonic_blocks: list[HarmonicBlock],
        melody_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> ArrangementBlueprint:
        beat_seconds = self._beat_seconds(analysis_result)
        notes: list[SourceNoteEvent] = []

        for block_index, block in enumerate(harmonic_blocks):
            bass_pitch, upper_pitches = self._left_hand_styled_voicing(block)
            overlap_with_melody = self._has_melody_overlap(melody_notes, block.start, block.start + block.duration)
            attenuation = 0.72 if overlap_with_melody else 1.0

            bass_duration = max(0.18, min(block.duration * 0.46, beat_seconds))
            chord_start = block.start + min(block.duration * 0.18, beat_seconds * 0.28)
            chord_duration = max(0.18, block.duration - (chord_start - block.start))

            notes.append(
                SourceNoteEvent(
                    pitch=bass_pitch,
                    start=round(block.start, 4),
                    duration=round(bass_duration, 4),
                    velocity=round(clamp(0.33 * attenuation, 0.22, 0.4), 3),
                    role=SourceNoteRole.bass,
                    hand_hint=HandAssignment.left,
                    phrase=block.phrase,
                    group_id=f"{block.token}-lvl3-bass-{block_index:03d}",
                    confidence=block.confidence,
                    lane=bass_pitch,
                )
            )

            for pitch_index, pitch in enumerate(upper_pitches):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(chord_start, 4),
                        duration=round(chord_duration * 0.92, 4),
                        velocity=round(clamp((0.26 + (pitch_index * 0.03)) * attenuation, 0.2, 0.36), 3),
                        role=SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=block.phrase,
                        group_id=f"{block.token}-lvl3-chord-{block_index:03d}",
                        confidence=block.confidence,
                        lane=pitch,
                    )
                )

            if block.duration >= beat_seconds * 1.7 and upper_pitches:
                touch_pitch = upper_pitches[0]
                notes.append(
                    SourceNoteEvent(
                        pitch=touch_pitch,
                        start=round(block.start + (block.duration * 0.64), 4),
                        duration=round(max(0.14, beat_seconds * 0.4), 4),
                        velocity=round(clamp(0.2 * attenuation, 0.16, 0.26), 3),
                        role=SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=block.phrase,
                        group_id=f"{block.token}-lvl3-touch-{block_index:03d}",
                        confidence=block.confidence,
                        lane=touch_pitch,
                    )
                )

        notes.extend(self._clone_melody(melody_notes, suffix="lvl3", velocity_boost=0.04))
        notes.extend(self._build_melody_octaves(melody_notes, beat_seconds))

        return ArrangementBlueprint(
            level=ArrangementLevel.level_3,
            label="Level 3",
            difficulty="Intermediate arrangement",
            description="Keeps the melody intact and adds only a little extra movement to the left hand.",
            accent_color="#f472b6",
            notes=sorted(notes, key=lambda note: (note.start, note.pitch, note.duration)),
        )

    def _build_harmonic_blocks(
        self,
        source_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[HarmonicBlock]:
        accompaniment_notes = self._select_accompaniment_notes(source_notes)
        if not accompaniment_notes:
            return []

        beat_seconds = self._beat_seconds(analysis_result)
        onset_cluster_window = max(0.05, beat_seconds * 0.14)
        harmonic_capture_window = max(0.32, beat_seconds * 0.8)
        minimum_block_spacing = max(0.45, beat_seconds * 1.5)

        anchor_notes = [note for note in accompaniment_notes if note.role == SourceNoteRole.bass] or accompaniment_notes
        anchor_times = self._cluster_times([note.start for note in anchor_notes], onset_cluster_window)
        anchor_times = self._collapse_anchor_times(anchor_times, minimum_block_spacing)
        if not anchor_times:
            return []

        blocks: list[HarmonicBlock] = []
        for index, anchor_time in enumerate(anchor_times):
            next_anchor = anchor_times[index + 1] if index + 1 < len(anchor_times) else analysis_result.total_duration_seconds
            capture_end = min(next_anchor, anchor_time + harmonic_capture_window)
            block_notes = self._notes_near_anchor(accompaniment_notes, anchor_time, capture_end, onset_cluster_window)
            if not block_notes:
                continue

            bass_pitch = self._select_bass_pitch(block_notes)
            chord_pitches = self._select_chord_pitches(block_notes, bass_pitch)
            phrase = self._dominant_phrase(block_notes) or self._phrase_for_time(anchor_time, analysis_result.section_markers)
            confidence = sum(note.confidence for note in block_notes) / len(block_notes)
            block_duration = max(0.24, next_anchor - anchor_time)

            blocks.append(
                HarmonicBlock(
                    token=f"block-{index:04d}",
                    start=round(anchor_time, 4),
                    duration=round(block_duration, 4),
                    phrase=phrase,
                    bass_pitch=bass_pitch,
                    chord_pitches=chord_pitches,
                    confidence=round(clamp(confidence, 0.45, 0.99), 3),
                )
            )

        return self._merge_harmonic_blocks(blocks)

    def _select_accompaniment_notes(self, source_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        left_hand_notes = [
            note
            for note in source_notes
            if note.hand_hint == HandAssignment.left and note.role in ACCOMPANIMENT_ROLES
        ]
        if left_hand_notes:
            return left_hand_notes

        accompaniment_notes = [note for note in source_notes if note.role in ACCOMPANIMENT_ROLES]
        if accompaniment_notes:
            return accompaniment_notes

        return [note for note in source_notes if note.role not in MELODY_ROLES]

    def _cluster_times(self, times: list[float], window: float) -> list[float]:
        if not times:
            return []
        ordered = sorted(times)
        clustered = [ordered[0]]
        for value in ordered[1:]:
            if value - clustered[-1] > window:
                clustered.append(value)
        return clustered

    def _collapse_anchor_times(self, times: list[float], minimum_spacing: float) -> list[float]:
        if not times:
            return []
        collapsed = [times[0]]
        for value in times[1:]:
            if value - collapsed[-1] >= minimum_spacing:
                collapsed.append(value)
        return collapsed

    def _notes_near_anchor(
        self,
        notes: list[SourceNoteEvent],
        anchor_time: float,
        capture_end: float,
        onset_window: float,
    ) -> list[SourceNoteEvent]:
        return [
            note
            for note in notes
            if (
                anchor_time - onset_window <= note.start < capture_end + onset_window
                or (note.start <= anchor_time + onset_window and note.start + note.duration > anchor_time + 0.01)
            )
        ]

    def _select_bass_pitch(self, notes: list[SourceNoteEvent]) -> int:
        bass_notes = [note for note in notes if note.role == SourceNoteRole.bass]
        if bass_notes:
            return min(bass_notes, key=lambda note: (abs(note.start - min(n.start for n in bass_notes)), note.pitch)).pitch
        return min(notes, key=lambda note: (note.pitch, note.start)).pitch

    def _select_chord_pitches(self, notes: list[SourceNoteEvent], bass_pitch: int) -> tuple[int, ...]:
        pitch_classes = [bass_pitch % 12]
        weighted: Counter[int] = Counter()

        for note in notes:
            weight = note.duration * note.velocity
            if note.role == SourceNoteRole.texture:
                weight *= 0.45
            elif note.role == SourceNoteRole.harmony:
                weight *= 1.0
            elif note.role == SourceNoteRole.bass:
                weight *= 1.1
            weighted[note.pitch % 12] += weight

        ranked = [pitch_class for pitch_class, _ in weighted.most_common() if pitch_class != bass_pitch % 12]
        pitch_classes.extend(ranked[:2])

        if len(pitch_classes) == 1:
            pitch_classes.append((bass_pitch + 7) % 12)

        return tuple(pitch_classes[:3])

    def _extract_melody_notes(self, source_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        melody_candidates = [note for note in source_notes if note.role in MELODY_ROLES]
        if not melody_candidates:
            melody_candidates = self._derive_top_voice(source_notes)

        grouped: list[list[SourceNoteEvent]] = []
        for note in sorted(melody_candidates, key=lambda item: (item.start, -item.pitch, item.duration)):
            if grouped and abs(note.start - grouped[-1][-1].start) <= 0.03:
                grouped[-1].append(note)
            else:
                grouped.append([note])

        melody: list[SourceNoteEvent] = []
        for index, group in enumerate(grouped):
            lead = max(group, key=lambda note: (note.pitch, note.velocity, note.duration))
            melody.append(
                SourceNoteEvent(
                    pitch=lead.pitch,
                    start=round(lead.start, 4),
                    duration=round(max(0.1, lead.duration), 4),
                    velocity=round(clamp(max(lead.velocity, 0.74), 0.72, 0.98), 3),
                    role=SourceNoteRole.melody if lead.role == SourceNoteRole.accent else lead.role,
                    hand_hint=HandAssignment.right,
                    phrase=lead.phrase,
                    group_id=f"{lead.group_id}-melody-{index:03d}",
                    confidence=lead.confidence,
                    lane=lead.pitch,
                )
            )

        return self._merge_melody_notes(melody)

    def _build_melody_octaves(self, melody_notes: list[SourceNoteEvent], beat_seconds: float) -> list[SourceNoteEvent]:
        octave_notes: list[SourceNoteEvent] = []
        for index, note in enumerate(melody_notes):
            if note.duration < beat_seconds * 0.9:
                continue
            if index % 3 != 0:
                continue
            doubled_pitch = note.pitch + 12
            if doubled_pitch > 96:
                continue

            octave_notes.append(
                SourceNoteEvent(
                    pitch=doubled_pitch,
                    start=round(note.start, 4),
                    duration=round(note.duration * 0.92, 4),
                    velocity=round(clamp(note.velocity * 0.7, 0.48, 0.68), 3),
                    role=SourceNoteRole.accent,
                    hand_hint=HandAssignment.right,
                    phrase=note.phrase,
                    group_id=f"{note.group_id}-octave-{index:03d}",
                    confidence=note.confidence,
                    lane=doubled_pitch,
                )
            )
        return octave_notes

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
                velocity=round(clamp(note.velocity + velocity_boost, 0.72, 0.99), 3),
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
        grouped: list[list[SourceNoteEvent]] = []
        for note in sorted(source_notes, key=lambda item: (item.start, -item.pitch, item.duration)):
            if grouped and abs(note.start - grouped[-1][-1].start) <= 0.03:
                grouped[-1].append(note)
            else:
                grouped.append([note])
        return [max(group, key=lambda note: (note.pitch, note.duration, note.velocity)) for group in grouped]

    def _merge_melody_notes(self, melody_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        merged: list[SourceNoteEvent] = []
        for note in melody_notes:
            if (
                merged
                and note.pitch == merged[-1].pitch
                and note.start <= merged[-1].start + merged[-1].duration + 0.02
                and (
                    note.start < merged[-1].start + merged[-1].duration - 0.01
                    or (
                        merged[-1].duration >= 0.45
                        and note.duration >= 0.45
                    )
                )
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

    def _dominant_phrase(self, notes: list[SourceNoteEvent]) -> str:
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

    def _merge_harmonic_blocks(self, blocks: list[HarmonicBlock]) -> list[HarmonicBlock]:
        if not blocks:
            return []

        merged = [blocks[0]]
        for block in blocks[1:]:
            previous = merged[-1]
            if (
                previous.chord_pitches == block.chord_pitches
                and abs((previous.start + previous.duration) - block.start) <= 0.08
            ):
                merged[-1] = HarmonicBlock(
                    token=previous.token,
                    start=previous.start,
                    duration=round((block.start + block.duration) - previous.start, 4),
                    phrase=previous.phrase,
                    bass_pitch=previous.bass_pitch,
                    chord_pitches=previous.chord_pitches,
                    confidence=round(max(previous.confidence, block.confidence), 3),
                )
            else:
                merged.append(block)
        return merged

    def _left_hand_block_voicing(self, block: HarmonicBlock) -> list[int]:
        bass_pitch = self._fit_pitch_class(block.bass_pitch % 12, lower=33, upper=43, target=block.bass_pitch)
        upper_pitches: list[int] = []

        for index, pitch_class in enumerate(block.chord_pitches[1:]):
            pitch = self._fit_pitch_class(pitch_class, lower=45, upper=56, target=50 + (index * 4))
            pitch = self._transpose_above(pitch, minimum=bass_pitch + 4, upper=56)
            upper_pitches.append(pitch)

        if not upper_pitches:
            upper_pitches.append(self._transpose_above(bass_pitch + 12, minimum=bass_pitch + 7, upper=56))

        return self._dedupe_sorted([bass_pitch, *upper_pitches])

    def _left_hand_styled_voicing(self, block: HarmonicBlock) -> tuple[int, list[int]]:
        bass_pitch = self._fit_pitch_class(block.bass_pitch % 12, lower=32, upper=42, target=block.bass_pitch)
        upper_pitches: list[int] = []

        for index, pitch_class in enumerate(block.chord_pitches[1:]):
            pitch = self._fit_pitch_class(pitch_class, lower=46, upper=58, target=51 + (index * 4))
            pitch = self._transpose_above(pitch, minimum=bass_pitch + 5, upper=58)
            upper_pitches.append(pitch)

        if not upper_pitches:
            upper_pitches.append(self._transpose_above(bass_pitch + 12, minimum=bass_pitch + 8, upper=58))

        return bass_pitch, self._dedupe_sorted(upper_pitches)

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
            return min(max(target, lower), upper)
        return min(candidates, key=lambda pitch: (abs(pitch - target), pitch))

    def _transpose_above(self, pitch: int, *, minimum: int, upper: int) -> int:
        candidate = pitch
        while candidate < minimum and candidate + 12 <= upper:
            candidate += 12
        while candidate > upper and candidate - 12 >= minimum:
            candidate -= 12
        return candidate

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
