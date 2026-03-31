from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import median

from mido import MidiFile, merge_tracks, tick2second

from app.models.domain import AnalysisResult, IngestionResult, ParsedSongMaterial, SectionDescriptor, SourceNoteEvent
from app.models.enums import HandAssignment, SourceNoteRole
from app.utils.music import NOTE_NAMES_SHARP, choose_hand_for_pitch

SECTION_COLORS = ["#7dd3fc", "#a78bfa", "#f9a8d4", "#facc15"]
SECTION_LABELS = ["Intro", "Verse", "Lift", "Chorus", "Bridge", "Finale"]
MAJOR_PROFILE = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MINOR_PROFILE = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


class MidiSongParser:
    allowed_suffixes = {".mid", ".midi"}

    def parse(self, *, song_id: str, file_path: Path, original_file_name: str) -> ParsedSongMaterial:
        suffix = file_path.suffix.lower()
        if suffix not in self.allowed_suffixes:
            raise ValueError("Only MIDI files are supported for upload right now.")

        midi = MidiFile(str(file_path))
        merged_track = merge_tracks(midi.tracks)

        current_tempo = 500000
        absolute_seconds = 0.0
        tempo_values: list[int] = []
        title = file_path.stem.replace("-", " ").replace("_", " ").strip().title() or "Uploaded MIDI"
        artist_name = "Local MIDI Upload"
        time_signature = "4/4"
        raw_notes: list[dict[str, float | int]] = []
        active_notes: dict[tuple[int, int], list[tuple[float, int]]] = defaultdict(list)

        for message in merged_track:
            absolute_seconds += tick2second(message.time, midi.ticks_per_beat, current_tempo)

            if message.is_meta:
                if message.type == "set_tempo":
                    current_tempo = int(message.tempo)
                    tempo_values.append(current_tempo)
                elif message.type == "track_name" and not title:
                    title = str(message.name or title).strip() or title
                elif message.type == "text" and not artist_name:
                    artist_name = str(message.text or artist_name).strip() or artist_name
                elif message.type == "time_signature":
                    time_signature = f"{message.numerator}/{message.denominator}"
                continue

            if message.type == "note_on" and message.velocity > 0:
                active_notes[(message.channel, message.note)].append((absolute_seconds, int(message.velocity)))
                continue

            if message.type not in {"note_off", "note_on"}:
                continue

            if message.type == "note_on" and message.velocity > 0:
                continue

            stack = active_notes.get((message.channel, message.note))
            if not stack:
                continue

            start_seconds, velocity = stack.pop()
            duration_seconds = max(0.05, absolute_seconds - start_seconds)
            raw_notes.append(
                {
                    "pitch": int(message.note),
                    "start": round(start_seconds, 4),
                    "duration": round(duration_seconds, 4),
                    "velocity": round(max(0.15, velocity / 127), 3),
                }
            )

        if not raw_notes:
            raise ValueError("No MIDI note events were found in the uploaded file.")

        bpm = self._resolve_bpm(tempo_values)
        duration_seconds = max(float(note["start"]) + float(note["duration"]) for note in raw_notes)
        tonic, mode = self._detect_key(raw_notes)
        source_notes = self._classify_notes(raw_notes, bpm)
        analysis = self._build_analysis(
            bpm=bpm,
            tonic=tonic,
            mode=mode,
            duration_seconds=duration_seconds,
            time_signature=time_signature,
        )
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
        seconds_per_beat = 60 / max(1, bpm)
        seconds_per_bar = seconds_per_beat * 4
        total_bars = max(1, round(duration_seconds / seconds_per_bar))
        beat_times: list[float] = []
        bar_markers: list[float] = []

        beat_cursor = 0.0
        while beat_cursor <= duration_seconds + 1e-6:
            beat_times.append(round(beat_cursor, 4))
            beat_cursor += seconds_per_beat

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

    def _classify_notes(self, notes: list[dict[str, float | int]], bpm: int) -> list[SourceNoteEvent]:
        onset_window = max(0.06, (60 / max(1, bpm)) * 0.25)
        grouped: dict[int, list[dict[str, float | int]]] = defaultdict(list)

        for note in sorted(notes, key=lambda item: (float(item["start"]), int(item["pitch"]))):
            bucket = int(round(float(note["start"]) / onset_window))
            grouped[bucket].append(note)

        source_notes: list[SourceNoteEvent] = []
        for bucket, group in sorted(grouped.items()):
            ordered = sorted(group, key=lambda item: int(item["pitch"]))
            highest_pitch = int(ordered[-1]["pitch"])
            lowest_pitch = int(ordered[0]["pitch"])

            for index, note in enumerate(ordered):
                pitch = int(note["pitch"])
                start = float(note["start"])
                duration = float(note["duration"])
                velocity = float(note["velocity"])
                beat_strength = ((start / (60 / max(1, bpm))) % 1) < 0.12

                if len(ordered) == 1:
                    if pitch < 55 and duration >= 0.4:
                        role = SourceNoteRole.bass
                    else:
                        role = SourceNoteRole.accent if velocity > 0.86 and beat_strength else SourceNoteRole.melody
                elif index == 0 and pitch <= min(60, lowest_pitch + 5):
                    role = SourceNoteRole.bass
                elif index == len(ordered) - 1:
                    role = SourceNoteRole.accent if velocity > 0.86 and beat_strength else SourceNoteRole.melody
                elif duration < onset_window * 1.9:
                    role = SourceNoteRole.texture
                else:
                    role = SourceNoteRole.harmony

                source_notes.append(
                    SourceNoteEvent(
                        pitch=pitch,
                        start=round(start, 4),
                        duration=round(duration, 4),
                        velocity=velocity,
                        role=role,
                        hand_hint=HandAssignment.left if role == SourceNoteRole.bass else choose_hand_for_pitch(pitch),
                        phrase=SECTION_LABELS[min(len(SECTION_LABELS) - 1, bucket % len(SECTION_LABELS))],
                        group_id=f"midi-{bucket:05d}-{pitch}",
                        confidence=0.98,
                        lane=pitch,
                    )
                )

        return source_notes

    def _rotate(self, values: list[float], offset: int) -> list[float]:
        if offset == 0:
            return values
        return values[-offset:] + values[:-offset]
