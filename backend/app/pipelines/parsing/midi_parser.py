from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import median

from mido import MidiFile, tick2second

from app.models.domain import AnalysisResult, IngestionResult, ParsedSongMaterial, SectionDescriptor, SourceNoteEvent
from app.models.enums import HandAssignment, SourceNoteRole
from app.utils.music import NOTE_NAMES_SHARP, choose_hand_for_pitch

SECTION_COLORS = ["#7dd3fc", "#a78bfa", "#f9a8d4", "#facc15"]
MAJOR_PROFILE = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MINOR_PROFILE = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


class MidiSongParser:
    allowed_suffixes = {".mid", ".midi"}

    def parse(self, *, song_id: str, file_path: Path, original_file_name: str) -> ParsedSongMaterial:
        suffix = file_path.suffix.lower()
        if suffix not in self.allowed_suffixes:
            raise ValueError("Only MIDI files are supported for upload right now.")

        midi = MidiFile(str(file_path))
        title, artist_name, time_signature, tempo_events, tempo_values = self._extract_metadata_and_tempo(midi, file_path)
        raw_notes = self._extract_raw_notes(midi, tempo_events)
        if not raw_notes:
            raise ValueError("No MIDI note events were found in the uploaded file.")

        bpm = self._resolve_bpm(tempo_values)
        duration_seconds = max(float(note["start"]) + float(note["duration"]) for note in raw_notes)
        tonic, mode = self._detect_key(raw_notes)
        analysis = self._build_analysis(
            bpm=bpm,
            tonic=tonic,
            mode=mode,
            duration_seconds=duration_seconds,
            time_signature=time_signature,
        )
        source_notes = self._classify_notes(raw_notes, analysis)

        ingestion = IngestionResult(
            youtube_url="",
            video_id=song_id,
            canonical_url="",
            title=title,
            artist_name=artist_name,
            duration_seconds=round(duration_seconds, 3),
            thumbnail_url=None,
            audio_mode="sampled-piano",
            audio_file_path=None,
            source_audio_url=None,
            source_metadata={
                "source_type": "midi",
                "original_file_name": original_file_name,
            },
        )
        return ParsedSongMaterial(
            ingestion_result=ingestion,
            analysis_result=analysis,
            source_notes=source_notes,
        )

    def _extract_metadata_and_tempo(
        self,
        midi: MidiFile,
        file_path: Path,
    ) -> tuple[str, str, str, list[tuple[int, int]], list[int]]:
        title = file_path.stem.replace("-", " ").replace("_", " ").strip().title() or "Uploaded MIDI"
        artist_name = "Local MIDI Upload"
        time_signature = "4/4"
        tempo_events: list[tuple[int, int]] = [(0, 500000)]
        tempo_values: list[int] = []

        for track in midi.tracks:
            absolute_tick = 0
            for message in track:
                absolute_tick += message.time
                if not message.is_meta:
                    continue

                if message.type == "set_tempo":
                    tempo = int(message.tempo)
                    tempo_events.append((absolute_tick, tempo))
                    tempo_values.append(tempo)
                elif message.type == "track_name" and title == file_path.stem.replace("-", " ").replace("_", " ").strip().title():
                    title = str(message.name or title).strip() or title
                elif message.type in {"text", "copyright"} and artist_name == "Local MIDI Upload":
                    text_value = str(getattr(message, "text", "") or "").strip()
                    if text_value:
                        artist_name = text_value
                elif message.type == "time_signature":
                    time_signature = f"{message.numerator}/{message.denominator}"

        deduped_tempos: list[tuple[int, int]] = []
        for tick, tempo in sorted(tempo_events, key=lambda item: item[0]):
            if deduped_tempos and deduped_tempos[-1][0] == tick:
                deduped_tempos[-1] = (tick, tempo)
            else:
                deduped_tempos.append((tick, tempo))

        return title, artist_name, time_signature, deduped_tempos, tempo_values

    def _extract_raw_notes(self, midi: MidiFile, tempo_events: list[tuple[int, int]]) -> list[dict[str, float | int]]:
        raw_notes: list[dict[str, float | int]] = []

        for track_index, track in enumerate(midi.tracks):
            absolute_tick = 0
            active_notes: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
            track_name = self._track_name(track).lower()

            for message in track:
                absolute_tick += message.time
                if message.is_meta:
                    continue

                if message.type == "note_on" and message.velocity > 0:
                    active_notes[(message.channel, message.note)].append((absolute_tick, int(message.velocity)))
                    continue

                if message.type not in {"note_off", "note_on"}:
                    continue

                stack = active_notes.get((message.channel, message.note))
                if not stack:
                    continue

                start_tick, velocity = stack.pop()
                start_seconds = self._ticks_to_seconds(start_tick, midi.ticks_per_beat, tempo_events)
                end_seconds = self._ticks_to_seconds(absolute_tick, midi.ticks_per_beat, tempo_events)
                duration_seconds = max(0.05, end_seconds - start_seconds)

                raw_notes.append(
                    {
                        "track_index": track_index,
                        "track_name": track_name,
                        "channel": int(message.channel),
                        "pitch": int(message.note),
                        "start": round(start_seconds, 4),
                        "duration": round(duration_seconds, 4),
                        "velocity": round(max(0.15, velocity / 127), 3),
                    }
                )

        return raw_notes

    def _ticks_to_seconds(
        self,
        absolute_tick: int,
        ticks_per_beat: int,
        tempo_events: list[tuple[int, int]],
    ) -> float:
        previous_tick = 0
        previous_tempo = tempo_events[0][1] if tempo_events else 500000
        total_seconds = 0.0

        for tick, tempo in tempo_events[1:]:
            if absolute_tick <= tick:
                break
            total_seconds += tick2second(tick - previous_tick, ticks_per_beat, previous_tempo)
            previous_tick = tick
            previous_tempo = tempo

        total_seconds += tick2second(absolute_tick - previous_tick, ticks_per_beat, previous_tempo)
        return total_seconds

    def _resolve_bpm(self, tempo_values: list[int]) -> int:
        if not tempo_values:
            return 120
        microseconds_per_beat = median(tempo_values)
        bpm = round(60_000_000 / microseconds_per_beat)
        return max(48, min(180, int(bpm)))

    def _detect_key(self, notes: list[dict[str, float | int]]) -> tuple[str, str]:
        pitch_classes = [0.0] * 12
        for note in notes:
            pitch_classes[int(note["pitch"]) % 12] += float(note["duration"]) * float(note["velocity"])

        if sum(pitch_classes) <= 0:
            return "C", "major"

        total = sum(pitch_classes)
        normalized = [value / total for value in pitch_classes]

        best_score = float("-inf")
        best_key = ("C", "major")
        for offset, tonic in enumerate(NOTE_NAMES_SHARP):
            major_score = sum(value * profile for value, profile in zip(normalized, self._rotate(MAJOR_PROFILE, offset)))
            minor_score = sum(value * profile for value, profile in zip(normalized, self._rotate(MINOR_PROFILE, offset)))
            if major_score > best_score:
                best_score = major_score
                best_key = (tonic, "major")
            if minor_score > best_score:
                best_score = minor_score
                best_key = (tonic, "minor")
        return best_key

    def _build_analysis(
        self,
        *,
        bpm: int,
        tonic: str,
        mode: str,
        duration_seconds: float,
        time_signature: str,
    ) -> AnalysisResult:
        numerator = 4
        denominator = 4
        signature = time_signature.split("/", maxsplit=1)
        if len(signature) == 2 and signature[0].isdigit() and signature[1].isdigit():
            numerator = max(1, int(signature[0]))
            denominator = max(1, int(signature[1]))

        seconds_per_quarter = 60 / max(1, bpm)
        seconds_per_bar = seconds_per_quarter * numerator * (4 / denominator)
        total_bars = max(1, round(duration_seconds / max(seconds_per_bar, 0.001)))
        beat_times: list[float] = []
        bar_markers: list[float] = []

        beat_cursor = 0.0
        while beat_cursor <= duration_seconds + 1e-6:
            beat_times.append(round(beat_cursor, 4))
            beat_cursor += seconds_per_quarter

        bar_cursor = 0.0
        while bar_cursor <= duration_seconds + 1e-6:
            bar_markers.append(round(bar_cursor, 4))
            bar_cursor += seconds_per_bar
        if not bar_markers or bar_markers[-1] < duration_seconds:
            bar_markers.append(round(duration_seconds, 4))

        section_markers: list[SectionDescriptor] = []
        segment_length = max(duration_seconds / 4, seconds_per_bar * 2)
        for index, label in enumerate(("Intro", "Verse", "Lift", "Finale")):
            start_seconds = round(index * segment_length, 3)
            if start_seconds >= duration_seconds:
                break
            section_markers.append(
                SectionDescriptor(
                    label=label,
                    start_seconds=start_seconds,
                    color=SECTION_COLORS[index % len(SECTION_COLORS)],
                )
            )

        return AnalysisResult(
            bpm=bpm,
            key_signature=f"{tonic} {mode}",
            tonic=tonic,
            mode=mode,
            time_signature=time_signature,
            total_bars=total_bars,
            total_duration_seconds=round(duration_seconds, 3),
            section_markers=section_markers,
            analysis_mode="symbolic-midi-analysis",
            beat_times=beat_times,
            bar_markers=bar_markers,
        )

    def _classify_notes(
        self,
        notes: list[dict[str, float | int]],
        analysis: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        beat_seconds = 60 / max(1, analysis.bpm)
        onset_window = max(0.05, beat_seconds * 0.16)
        grouped: dict[int, list[dict[str, float | int]]] = defaultdict(list)

        for note in sorted(notes, key=lambda item: (float(item["start"]), int(item["pitch"]))):
            bucket = int(round(float(note["start"]) / onset_window))
            grouped[bucket].append(note)

        melody_tracks = self._infer_melody_tracks(notes, onset_window)
        source_notes: list[SourceNoteEvent] = []

        for bucket, group in sorted(grouped.items()):
            ordered = sorted(group, key=lambda item: int(item["pitch"]))
            lowest_pitch = int(ordered[0]["pitch"])
            highest_pitch = int(ordered[-1]["pitch"])
            second_highest_pitch = int(ordered[-2]["pitch"]) if len(ordered) > 1 else highest_pitch

            for index, note in enumerate(ordered):
                pitch = int(note["pitch"])
                start = float(note["start"])
                duration = float(note["duration"])
                velocity = float(note["velocity"])
                track_index = int(note["track_index"])
                channel = int(note["channel"])
                beat_strength = ((start / beat_seconds) % 1) < 0.12
                track_is_melody = track_index in melody_tracks
                gap_from_next = pitch - second_highest_pitch if pitch == highest_pitch else 0

                role = self._resolve_role(
                    pitch=pitch,
                    duration=duration,
                    velocity=velocity,
                    lowest_pitch=lowest_pitch,
                    highest_pitch=highest_pitch,
                    group_size=len(ordered),
                    note_index=index,
                    beat_seconds=beat_seconds,
                    beat_strength=beat_strength,
                    track_is_melody=track_is_melody,
                    gap_from_next=gap_from_next,
                )

                phrase = self._phrase_for_time(start, analysis.section_markers)
                source_notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(start, 4),
                        duration=round(duration, 4),
                        velocity=velocity,
                        role=role,
                        hand_hint=HandAssignment.left if role == SourceNoteRole.bass else choose_hand_for_pitch(pitch),
                        phrase=phrase,
                        group_id=f"midi-{bucket:05d}-{track_index:02d}-{channel:02d}-{pitch}",
                        confidence=0.99 if track_is_melody or role in {SourceNoteRole.bass, SourceNoteRole.harmony} else 0.96,
                        lane=pitch,
                        track_index=track_index,
                        track_name=str(note.get("track_name", "")) or None,
                        channel=channel,
                    )
                )

        return source_notes

    def _infer_melody_tracks(
        self,
        notes: list[dict[str, float | int]],
        onset_window: float,
    ) -> set[int]:
        by_track: dict[int, list[dict[str, float | int]]] = defaultdict(list)
        for note in notes:
            by_track[int(note["track_index"])].append(note)

        candidates: list[tuple[float, int]] = []
        for track_index, track_notes in by_track.items():
            if len(track_notes) < 2:
                continue

            track_name = str(track_notes[0].get("track_name", "")).lower()
            average_pitch = sum(int(note["pitch"]) for note in track_notes) / len(track_notes)
            max_pitch = max(int(note["pitch"]) for note in track_notes)
            min_pitch = min(int(note["pitch"]) for note in track_notes)
            average_duration = sum(float(note["duration"]) for note in track_notes) / len(track_notes)
            onset_count = len({round(float(note["start"]) / onset_window) for note in track_notes})
            density = len(track_notes) / max(1, onset_count)
            monophonic_bonus = max(0.0, 2.2 - density)
            label_bonus = 0.0
            if "right" in track_name or "melody" in track_name:
                label_bonus += 28
            if "left" in track_name or "bass" in track_name:
                label_bonus -= 30
            if "staff-1" in track_name or "staff 1" in track_name:
                label_bonus += 8
            if "staff-2" in track_name or "staff 2" in track_name:
                label_bonus -= 8

            score = (
                average_pitch * 0.5
                + max_pitch * 0.3
                + average_duration * 12
                + monophonic_bonus * 18
                - max(0, 58 - min_pitch) * 0.12
                + label_bonus
            )

            if average_pitch >= 60 or max_pitch >= 72:
                candidates.append((score, track_index))

        if not candidates:
            return set()

        candidates.sort(reverse=True)
        best_score, best_track = candidates[0]
        selected = {best_track}

        explicit_right_tracks = {
            track_index
            for track_index, track_notes in by_track.items()
            if "right" in str(track_notes[0].get("track_name", "")).lower()
            or "melody" in str(track_notes[0].get("track_name", "")).lower()
        }
        explicit_left_tracks = {
            track_index
            for track_index, track_notes in by_track.items()
            if "left" in str(track_notes[0].get("track_name", "")).lower()
            or "bass" in str(track_notes[0].get("track_name", "")).lower()
        }
        selected.update(explicit_right_tracks)

        for score, track_index in candidates[1:]:
            if track_index in explicit_left_tracks:
                continue
            if best_score - score <= 6:
                selected.add(track_index)

        return selected

    def _resolve_role(
        self,
        *,
        pitch: int,
        duration: float,
        velocity: float,
        lowest_pitch: int,
        highest_pitch: int,
        group_size: int,
        note_index: int,
        beat_seconds: float,
        beat_strength: bool,
        track_is_melody: bool,
        gap_from_next: int,
    ) -> SourceNoteRole:
        if group_size == 1:
            if pitch < 55 and duration >= beat_seconds * 0.45:
                return SourceNoteRole.bass
            if track_is_melody and pitch >= 58:
                return SourceNoteRole.accent if velocity > 0.88 and beat_strength else SourceNoteRole.melody
            if pitch >= 68 and duration <= beat_seconds * 1.4:
                return SourceNoteRole.accent if velocity > 0.9 and beat_strength else SourceNoteRole.melody
            if duration < beat_seconds * 0.28:
                return SourceNoteRole.texture
            return SourceNoteRole.harmony if pitch >= 58 else SourceNoteRole.bass

        if note_index == 0 and pitch <= min(59, lowest_pitch + 5):
            return SourceNoteRole.bass

        if note_index == group_size - 1:
            if track_is_melody or (pitch >= 64 and gap_from_next >= 3):
                return SourceNoteRole.accent if velocity > 0.88 and beat_strength else SourceNoteRole.melody
            if pitch >= 72:
                return SourceNoteRole.melody

        if duration < beat_seconds * 0.24 and pitch > lowest_pitch + 4:
            return SourceNoteRole.texture

        return SourceNoteRole.harmony

    def _phrase_for_time(self, timestamp: float, sections: list[SectionDescriptor]) -> str:
        current_label = sections[0].label if sections else "Song"
        for section in sections:
            if timestamp >= section.start_seconds:
                current_label = section.label
            else:
                break
        return current_label

    def _track_name(self, track) -> str:
        for message in track:
            if message.is_meta and message.type == "track_name":
                return str(message.name or "").strip()
        return ""

    def _rotate(self, values: list[float], offset: int) -> list[float]:
        if offset == 0:
            return values
        return values[-offset:] + values[:-offset]
