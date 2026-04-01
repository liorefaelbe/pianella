from __future__ import annotations

from collections import Counter, defaultdict

from app.models.domain import AnalysisResult, ArrangementBlueprint, SourceNoteEvent
from app.models.enums import ArrangementLevel, HandAssignment, SourceNoteRole
from app.utils.music import clamp

MELODY_ROLES = {SourceNoteRole.melody, SourceNoteRole.accent}
ACCOMPANIMENT_ROLES = {SourceNoteRole.bass, SourceNoteRole.harmony, SourceNoteRole.texture}
PERCUSSION_TRACK_TOKENS = ("drum", "perc", "percussion", "kick", "snare", "hat", "cymbal", "tom", "clap", "shaker")


class MidiLessonBuilder:
    def generate(
        self,
        source_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> dict[str, ArrangementBlueprint]:
        ordered_notes = sorted(source_notes, key=lambda note: (note.start, note.pitch, note.duration))
        melody_track_ids = self._select_melody_track_ids(ordered_notes, analysis_result)
        accompaniment_track_ids = self._select_accompaniment_track_ids(ordered_notes, melody_track_ids, analysis_result)
        original_notes = self._select_relevant_original_notes(ordered_notes, analysis_result)

        melody_notes = self._extract_simple_melody(original_notes, melody_track_ids)
        accompaniment_source = self._extract_accompaniment_source_notes(
            original_notes,
            accompaniment_track_ids,
            melody_track_ids,
        )
        accompaniment_notes = self._build_accompaniment_chords(accompaniment_source, analysis_result)

        return {
            ArrangementLevel.level_1.value: ArrangementBlueprint(
                level=ArrangementLevel.level_1,
                label="Original",
                difficulty="Full song",
                description="The original playable material from the MIDI file, keeping only the main melody and accompaniment tracks.",
                accent_color="#f5c46b",
                notes=original_notes,
            ),
            ArrangementLevel.level_2.value: ArrangementBlueprint(
                level=ArrangementLevel.level_2,
                label="Chords",
                difficulty="Left-hand harmony",
                description="Simple accompaniment chords taken from the MIDI harmony track, without extra fills or invented notes.",
                accent_color="#8b5cf6",
                notes=accompaniment_notes,
            ),
            ArrangementLevel.level_3.value: ArrangementBlueprint(
                level=ArrangementLevel.level_3,
                label="Simple Piano",
                difficulty="Melody with soft chords",
                description="A simpler two-hand version with the main melody leading and a softer accompaniment underneath.",
                accent_color="#c084fc",
                notes=sorted([*self._soften_accompaniment(accompaniment_notes), *melody_notes], key=lambda note: (note.start, note.pitch, note.duration)),
            ),
        }

    def _select_melody_track_ids(self, notes: list[SourceNoteEvent], analysis_result: AnalysisResult) -> set[int]:
        by_track = self._group_by_track(notes)
        if not by_track:
            return set()

        explicit_tracks = {
            track_index
            for track_index, track_notes in by_track.items()
            if not self._is_excluded_track(track_notes, analysis_result)
            and any(self._looks_like_melody_track(note.track_name) for note in track_notes)
        }
        if explicit_tracks:
            return explicit_tracks

        scored: list[tuple[float, int]] = []
        for track_index, track_notes in by_track.items():
            if self._is_excluded_track(track_notes, analysis_result):
                continue
            average_pitch = sum(note.pitch for note in track_notes) / len(track_notes)
            melody_count = sum(1 for note in track_notes if note.role in MELODY_ROLES)
            right_count = sum(1 for note in track_notes if note.hand_hint == HandAssignment.right)
            unique_onsets = len({round(note.start, 2) for note in track_notes})
            density = len(track_notes) / max(1, unique_onsets)

            score = (
                average_pitch * 0.45
                + melody_count * 5.5
                + right_count * 1.8
                - density * 5.0
            )
            scored.append((score, track_index))

        scored.sort(reverse=True)
        if not scored:
            return set()

        best_score = scored[0][0]
        return {
            track_index
            for score, track_index in scored
            if score >= best_score - 8
        }

    def _select_accompaniment_track_ids(
        self,
        notes: list[SourceNoteEvent],
        melody_track_ids: set[int],
        analysis_result: AnalysisResult,
    ) -> set[int]:
        by_track = self._group_by_track(notes)
        if not by_track:
            return set()

        explicit_tracks = {
            track_index
            for track_index, track_notes in by_track.items()
            if not self._is_excluded_track(track_notes, analysis_result)
            and any(self._looks_like_accompaniment_track(note.track_name) for note in track_notes)
        }
        explicit_tracks -= melody_track_ids
        if explicit_tracks:
            return explicit_tracks

        scored: list[tuple[float, int]] = []
        for track_index, track_notes in by_track.items():
            if track_index in melody_track_ids or self._is_excluded_track(track_notes, analysis_result):
                continue

            average_pitch = sum(note.pitch for note in track_notes) / len(track_notes)
            accompaniment_count = sum(1 for note in track_notes if note.role in ACCOMPANIMENT_ROLES)
            left_count = sum(1 for note in track_notes if note.hand_hint == HandAssignment.left)
            polyphonic_bonus = len(track_notes) / max(1, len({round(note.start, 2) for note in track_notes}))

            score = (
                accompaniment_count * 4.6
                + left_count * 2.0
                + polyphonic_bonus * 4.0
                - average_pitch * 0.28
            )
            scored.append((score, track_index))

        scored.sort(reverse=True)
        if not scored:
            return set()

        best_score = scored[0][0]
        return {
            track_index
            for score, track_index in scored
            if score >= best_score - 10
        }

    def _select_relevant_original_notes(
        self,
        notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        by_track = self._group_by_track(notes)
        allowed_track_ids = {
            track_index
            for track_index, track_notes in by_track.items()
            if not self._is_excluded_track(track_notes, analysis_result)
        }
        if allowed_track_ids:
            filtered = [note for note in notes if note.track_index in allowed_track_ids]
            if filtered:
                return filtered

        return [
            note
            for note in notes
            if note.role in MELODY_ROLES or (note.role in ACCOMPANIMENT_ROLES and note.hand_hint == HandAssignment.left)
        ]

    def _extract_simple_melody(self, notes: list[SourceNoteEvent], melody_track_ids: set[int]) -> list[SourceNoteEvent]:
        candidates = [
            note
            for note in notes
            if (
                (melody_track_ids and note.track_index in melody_track_ids and note.hand_hint != HandAssignment.left)
                or note.role in MELODY_ROLES
            )
        ]
        if not candidates:
            candidates = [note for note in notes if note.hand_hint == HandAssignment.right]

        onset_groups: list[list[SourceNoteEvent]] = []
        for note in sorted(candidates, key=lambda item: (item.start, -item.pitch, item.duration)):
            if onset_groups and abs(note.start - onset_groups[-1][0].start) <= 0.045:
                onset_groups[-1].append(note)
            else:
                onset_groups.append([note])

        melody: list[SourceNoteEvent] = []
        for index, group in enumerate(onset_groups):
            chosen = max(group, key=lambda note: (note.pitch, note.velocity, note.duration))
            melody.append(
                SourceNoteEvent(
                    pitch=chosen.pitch,
                    start=round(chosen.start, 4),
                    duration=round(max(0.06, chosen.duration), 4),
                    velocity=round(clamp(max(chosen.velocity, 0.72), 0.58, 0.98), 3),
                    role=SourceNoteRole.melody if chosen.role == SourceNoteRole.accent else chosen.role,
                    hand_hint=HandAssignment.right,
                    phrase=chosen.phrase,
                    group_id=f"{chosen.group_id}-simple-melody-{index:03d}",
                    confidence=chosen.confidence,
                    lane=chosen.lane,
                    track_index=chosen.track_index,
                    track_name=chosen.track_name,
                    channel=chosen.channel,
                )
            )

        return melody

    def _extract_accompaniment_source_notes(
        self,
        notes: list[SourceNoteEvent],
        accompaniment_track_ids: set[int],
        melody_track_ids: set[int],
    ) -> list[SourceNoteEvent]:
        accompaniment = [
            note
            for note in notes
            if note.track_index in accompaniment_track_ids and note.role in ACCOMPANIMENT_ROLES
        ]
        if accompaniment:
            return accompaniment

        accompaniment = [
            note
            for note in notes
            if note.hand_hint == HandAssignment.left and note.role in ACCOMPANIMENT_ROLES and note.track_index not in melody_track_ids
        ]
        if accompaniment:
            return accompaniment

        return [
            note
            for note in notes
            if note.role in ACCOMPANIMENT_ROLES and note.hand_hint != HandAssignment.right
        ]

    def _build_accompaniment_chords(
        self,
        accompaniment_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        if not accompaniment_notes:
            return []

        ordered = sorted(accompaniment_notes, key=lambda note: (note.start, note.pitch, note.duration))
        beat_seconds = 60.0 / max(1, analysis_result.bpm)
        final_end = max(analysis_result.total_duration_seconds, max(note.start + note.duration for note in ordered))
        grouped_windows = self._group_accompaniment_windows(ordered, beat_seconds)
        chord_blocks: list[dict[str, object]] = []
        for index, window_notes in enumerate(grouped_windows):
            chord_pitches = self._select_source_chord_pitches(window_notes)
            if not chord_pitches:
                continue

            start = min(note.start for note in window_notes)
            next_start = grouped_windows[index + 1][0].start if index + 1 < len(grouped_windows) else final_end
            end = max(next_start, max(note.start + note.duration for note in window_notes))

            chord_blocks.append(
                {
                    "start": round(start, 4),
                    "end": round(end, 4),
                    "phrase": self._dominant_phrase(window_notes),
                    "pitches": chord_pitches,
                    "signature": tuple(pitch % 12 for pitch in chord_pitches),
                    "confidence": round(sum(note.confidence for note in window_notes) / len(window_notes), 3),
                }
            )

        notes: list[SourceNoteEvent] = []
        for block_index, block in enumerate(chord_blocks):
            pitches = list(block["pitches"])
            start = float(block["start"])
            duration = max(0.18, float(block["end"]) - start)
            phrase = str(block["phrase"])
            confidence = float(block["confidence"])

            for pitch_index, pitch in enumerate(pitches):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(start, 4),
                        duration=round(duration, 4),
                        velocity=round(clamp(0.42 + (pitch_index * 0.05), 0.34, 0.56), 3),
                        role=SourceNoteRole.bass if pitch_index == 0 else SourceNoteRole.harmony,
                        hand_hint=HandAssignment.left,
                        phrase=phrase,
                        group_id=f"midi-chord-{block_index:04d}",
                        confidence=confidence,
                        lane=pitch,
                    )
                )

        return notes

    def _group_accompaniment_windows(
        self,
        ordered_notes: list[SourceNoteEvent],
        beat_seconds: float,
    ) -> list[list[SourceNoteEvent]]:
        windows: list[list[SourceNoteEvent]] = []
        current_window: list[SourceNoteEvent] = []

        for note in ordered_notes:
            if not current_window:
                current_window = [note]
                continue

            previous = current_window[-1]
            current_lowest = min(entry.pitch for entry in current_window)
            current_pitch_classes = {entry.pitch % 12 for entry in current_window}
            elapsed = note.start - current_window[0].start
            time_gap = note.start - previous.start

            starts_new_window = (
                time_gap > beat_seconds * 1.15
                or note.pitch <= current_lowest - 4
                or (elapsed >= beat_seconds * 1.8 and note.pitch % 12 not in current_pitch_classes)
            )

            if starts_new_window:
                windows.append(current_window)
                current_window = [note]
                continue

            current_window.append(note)

        if current_window:
            windows.append(current_window)

        return windows

    def _select_source_chord_pitches(self, notes: list[SourceNoteEvent]) -> list[int]:
        sorted_notes = sorted(notes, key=lambda note: (note.pitch, note.start))
        bass = min(sorted_notes, key=lambda note: (note.pitch, note.start))
        by_pitch_class: dict[int, list[SourceNoteEvent]] = defaultdict(list)
        for note in sorted_notes:
            by_pitch_class[note.pitch % 12].append(note)

        weighted_pitch_classes = sorted(
            by_pitch_class.items(),
            key=lambda item: (
                -sum(entry.duration * entry.velocity for entry in item[1]),
                min(entry.pitch for entry in item[1]),
            ),
        )

        chosen_pitch_classes = [bass.pitch % 12]
        for pitch_class, _entries in weighted_pitch_classes:
            if pitch_class not in chosen_pitch_classes:
                chosen_pitch_classes.append(pitch_class)
            if len(chosen_pitch_classes) >= 3:
                break

        selected_pitches = [bass.pitch]
        for pitch_class in chosen_pitch_classes[1:]:
            candidates = [
                entry.pitch
                for entry in by_pitch_class[pitch_class]
                if entry.pitch >= bass.pitch + 3 and entry.pitch <= bass.pitch + 24
            ]
            if not candidates:
                candidates = [entry.pitch for entry in by_pitch_class[pitch_class]]
            if candidates:
                selected_pitches.append(min(candidates))

        return sorted(set(selected_pitches))

    def _soften_accompaniment(self, accompaniment_notes: list[SourceNoteEvent]) -> list[SourceNoteEvent]:
        return [
            SourceNoteEvent(
                pitch=note.pitch,
                start=note.start,
                duration=note.duration,
                velocity=round(clamp(note.velocity * 0.62, 0.18, 0.38), 3),
                role=note.role,
                hand_hint=HandAssignment.left,
                phrase=note.phrase,
                group_id=f"{note.group_id}-simple",
                confidence=note.confidence,
                lane=note.lane,
                track_index=note.track_index,
                track_name=note.track_name,
                channel=note.channel,
            )
            for note in accompaniment_notes
        ]

    def _group_by_track(self, notes: list[SourceNoteEvent]) -> dict[int, list[SourceNoteEvent]]:
        grouped: dict[int, list[SourceNoteEvent]] = defaultdict(list)
        for note in notes:
            if note.track_index is not None:
                grouped[note.track_index].append(note)
        return grouped

    def _dominant_phrase(self, notes: list[SourceNoteEvent]) -> str:
        phrases = Counter(note.phrase for note in notes if note.phrase)
        return phrases.most_common(1)[0][0] if phrases else "Song"

    def _looks_like_melody_track(self, track_name: str | None) -> bool:
        name = (track_name or "").lower()
        return any(token in name for token in ("right", "melody", "staff-1", "staff 1"))

    def _looks_like_accompaniment_track(self, track_name: str | None) -> bool:
        name = (track_name or "").lower()
        return any(token in name for token in ("left", "bass", "staff-2", "staff 2", "accomp"))

    def _is_excluded_track(self, track_notes: list[SourceNoteEvent], analysis_result: AnalysisResult) -> bool:
        if any(note.channel == 9 for note in track_notes):
            return True

        name = (track_notes[0].track_name or "").lower()
        if any(token in name for token in PERCUSSION_TRACK_TOKENS):
            return True

        unique_onsets = len({round(note.start, 2) for note in track_notes})
        density = len(track_notes) / max(1, unique_onsets)
        average_duration = sum(note.duration for note in track_notes) / len(track_notes)
        texture_ratio = sum(1 for note in track_notes if note.role == SourceNoteRole.texture) / len(track_notes)
        average_pitch = sum(note.pitch for note in track_notes) / len(track_notes)
        beat_seconds = 60.0 / max(1, analysis_result.bpm)

        if texture_ratio >= 0.82 and density >= 3.4 and average_duration <= beat_seconds * 0.3:
            return True

        return False
