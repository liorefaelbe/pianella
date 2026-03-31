from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from random import Random

from app.models.domain import AnalysisResult, IngestionResult, SectionDescriptor, SourceNoteEvent
from app.models.enums import HandAssignment, SourceNoteRole
from app.utils.music import NOTE_NAME_TO_PC, chord_tone_pitches, degree_to_midi

MAJOR_PROGRESSIONS = [
    [0, 4, 5, 3],
    [0, 5, 3, 4],
    [5, 3, 0, 4],
]
MINOR_PROGRESSIONS = [
    [0, 5, 2, 6],
    [0, 6, 5, 6],
    [0, 3, 6, 5],
]
MELODY_PATTERNS = [
    [(0, 0.5), (1, 0.5), (2, 1.0), (4, 0.5), (2, 0.5), (1, 1.0)],
    [(0, 1.0), (2, 0.5), (4, 0.5), (5, 1.0), (4, 0.5), (2, 0.5)],
    [(4, 0.5), (2, 0.5), (1, 1.0), (0, 0.5), (1, 0.5), (2, 1.0)],
]
TEXTURE_PATTERNS = [
    [0, 1, 2, 1, 4, 2, 1, 2],
    [0, 2, 1, 2, 4, 2, 1, 0],
    [0, 1, 4, 2, 1, 2, 4, 5],
]


class MockTranscriber:
    def transcribe(self, ingestion_result: IngestionResult, analysis_result: AnalysisResult) -> list[SourceNoteEvent]:
        audio_path = Path(ingestion_result.audio_file_path) if ingestion_result.audio_file_path else None
        if audio_path and audio_path.exists():
            for strategy in (self._transcribe_with_basic_pitch, self._transcribe_from_audio):
                try:
                    notes = strategy(audio_path, analysis_result)
                    if notes:
                        return notes
                except Exception:
                    continue

        return self._transcribe_mock(ingestion_result, analysis_result)

    def _transcribe_with_basic_pitch(self, audio_path: Path, analysis_result: AnalysisResult) -> list[SourceNoteEvent]:
        try:
            from basic_pitch.inference import predict
        except ImportError:
            return []

        _, _, note_events = predict(str(audio_path))
        if not note_events:
            return []

        detected_notes: list[SourceNoteEvent] = []
        for index, event in enumerate(note_events):
            start_time = float(event[0])
            end_time = float(event[1])
            pitch = int(round(float(event[2])))
            confidence = float(event[3]) if len(event) > 3 else 0.8

            if pitch < 21 or pitch > 108 or end_time <= start_time:
                continue

            duration = max(0.08, end_time - start_time)
            phrase = self._phrase_for_time(start_time, analysis_result.section_markers)
            detected_notes.append(
                SourceNoteEvent(
                    pitch=pitch,
                    start=round(start_time, 4),
                    duration=round(duration, 4),
                    velocity=round(0.42 + (0.5 * max(0.0, min(1.0, confidence))), 3),
                    role=SourceNoteRole.harmony,
                    hand_hint=HandAssignment.left if pitch < 60 else HandAssignment.right,
                    phrase=phrase,
                    group_id=f"basic-pitch-{index:05d}",
                    confidence=round(confidence, 3),
                    lane=pitch,
                )
            )

        return self._classify_detected_notes(detected_notes, analysis_result)

    def _transcribe_from_audio(self, audio_path: Path, analysis_result: AnalysisResult) -> list[SourceNoteEvent]:
        import librosa
        import numpy as np

        hop_length = 512
        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        if y.size == 0:
            return []

        harmonic, _ = librosa.effects.hpss(y)
        source = harmonic if np.any(harmonic) else y

        chroma = librosa.feature.chroma_cqt(y=source, sr=sr, hop_length=hop_length)
        rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop_length)[0]
        f0, _, _ = librosa.pyin(
            source,
            fmin=librosa.note_to_hz("C3"),
            fmax=librosa.note_to_hz("C6"),
            sr=sr,
            hop_length=hop_length,
        )
        frame_times = librosa.times_like(rms, sr=sr, hop_length=hop_length)

        melody_notes = self._extract_melody_notes(
            f0=f0,
            frame_times=frame_times,
            rms=rms,
            analysis_result=analysis_result,
        )
        accompaniment_notes = self._extract_harmony_and_texture(
            chroma=chroma,
            rms=rms,
            sr=sr,
            hop_length=hop_length,
            analysis_result=analysis_result,
        )

        if len(melody_notes) < max(8, analysis_result.total_bars // 4):
            accompaniment_notes.extend(self._build_guided_melody_from_bars(analysis_result, chroma, sr, hop_length))

        notes = melody_notes + accompaniment_notes
        return sorted(notes, key=lambda note: (note.start, note.pitch, note.duration))

    def _extract_melody_notes(
        self,
        *,
        f0,
        frame_times,
        rms,
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        import librosa
        import numpy as np

        if f0 is None or len(f0) == 0:
            return []

        midi_values = librosa.hz_to_midi(f0)
        rms_min = float(np.nanmin(rms)) if rms.size else 0.0
        rms_max = float(np.nanmax(rms)) if rms.size else 1.0

        notes: list[SourceNoteEvent] = []
        start_index: int | None = None
        current_pitch: int | None = None

        def flush(end_index: int) -> None:
            nonlocal start_index, current_pitch
            if start_index is None or current_pitch is None or end_index <= start_index:
                start_index = None
                current_pitch = None
                return

            start_time = float(frame_times[start_index])
            end_time = float(frame_times[min(end_index, len(frame_times) - 1)])
            duration = max(0.08, end_time - start_time)
            if duration < 0.12:
                start_index = None
                current_pitch = None
                return

            frame_slice = rms[start_index:end_index]
            mean_rms = float(np.mean(frame_slice)) if frame_slice.size else rms_min
            velocity = 0.56 + (0.36 * self._normalize(mean_rms, rms_min, rms_max))
            phrase = self._phrase_for_time(start_time, analysis_result.section_markers)
            notes.append(
                SourceNoteEvent(
                    pitch=int(current_pitch),
                    start=round(start_time, 4),
                    duration=round(duration, 4),
                    velocity=round(min(0.95, velocity), 3),
                    role=SourceNoteRole.melody,
                    hand_hint=HandAssignment.right,
                    phrase=phrase,
                    group_id=f"melody-{int(start_time * 1000):06d}",
                    confidence=0.88,
                    lane=int(current_pitch),
                )
            )
            start_index = None
            current_pitch = None

        for index, midi_value in enumerate(midi_values):
            if np.isnan(midi_value):
                flush(index)
                continue

            quantized_pitch = int(round(float(midi_value)))
            if quantized_pitch < 48 or quantized_pitch > 90:
                flush(index)
                continue

            if start_index is None:
                start_index = index
                current_pitch = quantized_pitch
                continue

            if current_pitch is not None and abs(quantized_pitch - current_pitch) > 1:
                flush(index)
                start_index = index
                current_pitch = quantized_pitch

        flush(len(midi_values) - 1)
        return notes

    def _extract_harmony_and_texture(
        self,
        *,
        chroma,
        rms,
        sr: int,
        hop_length: int,
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        import numpy as np

        notes: list[SourceNoteEvent] = []
        bars = analysis_result.bar_markers or self._bar_markers_from_duration(
            analysis_result.total_duration_seconds,
            analysis_result.bpm,
        )

        for bar_index in range(max(0, len(bars) - 1)):
            bar_start = float(bars[bar_index])
            bar_end = float(bars[bar_index + 1])
            if bar_end <= bar_start:
                continue

            start_frame = self._time_to_frame(bar_start, sr, hop_length, chroma.shape[1])
            end_frame = self._time_to_frame(bar_end, sr, hop_length, chroma.shape[1])
            segment = chroma[:, start_frame:end_frame]
            if segment.size == 0:
                continue

            chord_root, chord_quality, confidence = self._infer_chord(segment.mean(axis=1))
            phrase = self._phrase_for_time(bar_start, analysis_result.section_markers)
            bar_duration = max(0.32, bar_end - bar_start)
            half_bar = bar_duration / 2
            quarter_bar = bar_duration / 4
            rms_segment = rms[start_frame:end_frame]
            energy = float(np.mean(rms_segment)) if rms_segment.size else 0.1
            dynamic = 0.48 + (0.28 * self._normalize(energy, float(np.min(rms)), float(np.max(rms) or 1.0)))

            third_interval = 4 if chord_quality == "major" else 3
            chord_pitches = [
                self._pitch_class_to_midi(chord_root, 4),
                self._pitch_class_to_midi((chord_root + third_interval) % 12, 4),
                self._pitch_class_to_midi((chord_root + 7) % 12, 4),
            ]
            bass_root = self._pitch_class_to_midi(chord_root, 2)
            bass_fifth = self._pitch_class_to_midi((chord_root + 7) % 12, 2)

            notes.append(
                SourceNoteEvent(
                    pitch=bass_root,
                    start=round(bar_start, 4),
                    duration=round(half_bar, 4),
                    velocity=round(min(0.9, dynamic + 0.1), 3),
                    role=SourceNoteRole.bass,
                    hand_hint=HandAssignment.left,
                    phrase=phrase,
                    group_id=f"bar-{bar_index:03d}-bass",
                    confidence=confidence,
                    lane=bass_root,
                )
            )
            notes.append(
                SourceNoteEvent(
                    pitch=bass_fifth,
                    start=round(bar_start + half_bar, 4),
                    duration=round(half_bar, 4),
                    velocity=round(dynamic, 3),
                    role=SourceNoteRole.bass,
                    hand_hint=HandAssignment.left,
                    phrase=phrase,
                    group_id=f"bar-{bar_index:03d}-bass",
                    confidence=confidence,
                    lane=bass_fifth,
                )
            )

            for onset in (bar_start, bar_start + half_bar):
                for chord_pitch in chord_pitches:
                    notes.append(
                        SourceNoteEvent(
                            pitch=chord_pitch,
                            start=round(onset, 4),
                            duration=round(half_bar * 0.98, 4),
                            velocity=round(min(0.84, dynamic), 3),
                            role=SourceNoteRole.harmony,
                            hand_hint=HandAssignment.right,
                            phrase=phrase,
                            group_id=f"bar-{bar_index:03d}-harmony",
                            confidence=confidence,
                            lane=chord_pitch,
                        )
                    )

            if confidence > 0.25:
                arpeggio_pattern = [0, 1, 2, 1, 0, 2, 1, 2]
                for texture_index, chord_index in enumerate(arpeggio_pattern[: max(4, int(round(bar_duration / quarter_bar)) * 2)]):
                    texture_start = bar_start + (texture_index * quarter_bar / 2)
                    if texture_start >= bar_end:
                        break
                    texture_pitch = chord_pitches[chord_index % len(chord_pitches)] + (12 if texture_index % 3 == 0 else 0)
                    notes.append(
                        SourceNoteEvent(
                            pitch=texture_pitch,
                            start=round(texture_start, 4),
                            duration=round(min(quarter_bar, bar_end - texture_start) * 0.75, 4),
                            velocity=round(max(0.36, dynamic - 0.08), 3),
                            role=SourceNoteRole.texture,
                            hand_hint=HandAssignment.right,
                            phrase=phrase,
                            group_id=f"bar-{bar_index:03d}-texture",
                            confidence=confidence,
                            lane=texture_pitch,
                        )
                    )

        return notes

    def _classify_detected_notes(
        self,
        detected_notes: list[SourceNoteEvent],
        analysis_result: AnalysisResult,
    ) -> list[SourceNoteEvent]:
        grouped: dict[int, list[SourceNoteEvent]] = {}
        for note in sorted(detected_notes, key=lambda item: (item.start, item.pitch)):
            bucket = int(note.start / 0.35)
            grouped.setdefault(bucket, []).append(note)

        classified: list[SourceNoteEvent] = []
        for bucket_notes in grouped.values():
            highest_pitch = max(note.pitch for note in bucket_notes)
            lowest_pitch = min(note.pitch for note in bucket_notes)
            for note in bucket_notes:
                role = SourceNoteRole.harmony
                if note.pitch == highest_pitch and note.pitch >= 60:
                    role = SourceNoteRole.melody if note.duration >= 0.14 else SourceNoteRole.accent
                elif note.pitch == lowest_pitch and note.pitch < 60:
                    role = SourceNoteRole.bass
                elif note.duration < 0.2:
                    role = SourceNoteRole.texture

                classified.append(
                    SourceNoteEvent(
                        pitch=note.pitch,
                        start=note.start,
                        duration=note.duration,
                        velocity=note.velocity,
                        role=role,
                        hand_hint=HandAssignment.left if note.pitch < 60 else HandAssignment.right,
                        phrase=self._phrase_for_time(note.start, analysis_result.section_markers),
                        group_id=note.group_id,
                        confidence=note.confidence,
                        lane=note.pitch,
                    )
                )

        return sorted(classified, key=lambda item: (item.start, item.pitch, item.duration))

    def _build_guided_melody_from_bars(self, analysis_result: AnalysisResult, chroma, sr: int, hop_length: int) -> list[SourceNoteEvent]:
        notes: list[SourceNoteEvent] = []
        bars = analysis_result.bar_markers or self._bar_markers_from_duration(
            analysis_result.total_duration_seconds,
            analysis_result.bpm,
        )
        for bar_index in range(max(0, len(bars) - 1)):
            bar_start = float(bars[bar_index])
            bar_end = float(bars[bar_index + 1])
            start_frame = self._time_to_frame(bar_start, sr, hop_length, chroma.shape[1])
            end_frame = self._time_to_frame(bar_end, sr, hop_length, chroma.shape[1])
            segment = chroma[:, start_frame:end_frame]
            if segment.size == 0:
                continue

            root_pc, quality, confidence = self._infer_chord(segment.mean(axis=1))
            top_interval = 4 if quality == "major" else 3
            melody_pitch = self._pitch_class_to_midi((root_pc + top_interval) % 12, 5)
            duration = max(0.2, (bar_end - bar_start) / 2)
            phrase = self._phrase_for_time(bar_start, analysis_result.section_markers)
            notes.append(
                SourceNoteEvent(
                    pitch=melody_pitch,
                    start=round(bar_start, 4),
                    duration=round(duration, 4),
                    velocity=round(0.68 + (0.18 * confidence), 3),
                    role=SourceNoteRole.accent,
                    hand_hint=HandAssignment.right,
                    phrase=phrase,
                    group_id=f"bar-{bar_index:03d}-guide",
                    confidence=confidence,
                    lane=melody_pitch,
                )
            )
        return notes

    def _infer_chord(self, chroma_vector) -> tuple[int, str, float]:
        import numpy as np

        vector = np.asarray(chroma_vector, dtype=float)
        if vector.sum() <= 0:
            return 0, "major", 0.0
        vector /= vector.sum()

        templates = {
            "major": np.asarray([1.0, 0.05, 0.2, 0.05, 0.95, 0.15, 0.05, 0.85, 0.1, 0.18, 0.05, 0.12]),
            "minor": np.asarray([1.0, 0.05, 0.16, 0.9, 0.08, 0.18, 0.05, 0.84, 0.12, 0.05, 0.18, 0.1]),
        }

        best_root = 0
        best_quality = "major"
        best_score = float("-inf")
        for root in range(12):
            for quality, template in templates.items():
                score = float(np.dot(vector, np.roll(template, root)))
                if score > best_score:
                    best_score = score
                    best_root = root
                    best_quality = quality

        confidence = max(0.0, min(1.0, (best_score - 0.12) / 0.9))
        return best_root, best_quality, round(confidence, 3)

    def _phrase_for_time(self, timestamp: float, sections: list[SectionDescriptor]) -> str:
        active_label = sections[0].label if sections else "Song"
        for section in sections:
            if timestamp >= section.start_seconds:
                active_label = section.label
            else:
                break
        return active_label

    def _time_to_frame(self, time_seconds: float, sr: int, hop_length: int, total_frames: int) -> int:
        import librosa

        return int(min(total_frames, max(0, librosa.time_to_frames(time_seconds, sr=sr, hop_length=hop_length))))

    def _normalize(self, value: float, minimum: float, maximum: float) -> float:
        if maximum <= minimum:
            return 0.5
        return max(0.0, min(1.0, (value - minimum) / (maximum - minimum)))

    def _pitch_class_to_midi(self, pitch_class: int, octave: int) -> int:
        return ((octave + 1) * 12) + pitch_class

    def _bar_markers_from_duration(self, total_duration_seconds: float, bpm: int) -> list[float]:
        seconds_per_bar = (4 * 60.0) / max(1, bpm)
        values = [0.0]
        current = seconds_per_bar
        while current <= total_duration_seconds + 1e-6:
            values.append(round(current, 4))
            current += seconds_per_bar
        if values[-1] < total_duration_seconds:
            values.append(round(total_duration_seconds, 4))
        return values

    def _transcribe_mock(self, ingestion_result: IngestionResult, analysis_result: AnalysisResult) -> list[SourceNoteEvent]:
        seed = int(sha256(ingestion_result.video_id.encode("utf-8")).hexdigest()[:12], 16)
        rng = Random(seed)
        tonic_pc = NOTE_NAME_TO_PC[analysis_result.tonic]
        progression_bank = MAJOR_PROGRESSIONS if analysis_result.mode == "major" else MINOR_PROGRESSIONS
        progression = progression_bank[seed % len(progression_bank)]
        beats_per_bar = 4
        seconds_per_beat = 60.0 / analysis_result.bpm

        notes: list[SourceNoteEvent] = []
        section_divisor = max(1, analysis_result.total_bars // max(1, len(analysis_result.section_markers)))

        for bar_index in range(analysis_result.total_bars):
            chord_degree = progression[bar_index % len(progression)]
            bar_start = bar_index * beats_per_bar * seconds_per_beat
            section_index = min(bar_index // section_divisor, len(analysis_result.section_markers) - 1)
            phrase = analysis_result.section_markers[section_index].label
            group_id = f"bar-{bar_index:02d}"

            notes.extend(
                self._build_bass(
                    tonic_pc=tonic_pc,
                    mode=analysis_result.mode,
                    chord_degree=chord_degree,
                    bar_start=bar_start,
                    seconds_per_beat=seconds_per_beat,
                    phrase=phrase,
                    group_id=group_id,
                    rng=rng,
                )
            )
            notes.extend(
                self._build_harmony(
                    tonic_pc=tonic_pc,
                    mode=analysis_result.mode,
                    chord_degree=chord_degree,
                    bar_start=bar_start,
                    seconds_per_beat=seconds_per_beat,
                    phrase=phrase,
                    group_id=group_id,
                    include_seventh=bar_index % 4 == 3,
                )
            )
            notes.extend(
                self._build_texture(
                    tonic_pc=tonic_pc,
                    mode=analysis_result.mode,
                    chord_degree=chord_degree,
                    bar_start=bar_start,
                    seconds_per_beat=seconds_per_beat,
                    phrase=phrase,
                    group_id=group_id,
                    pattern_index=(seed + bar_index) % len(TEXTURE_PATTERNS),
                )
            )
            notes.extend(
                self._build_melody(
                    tonic_pc=tonic_pc,
                    mode=analysis_result.mode,
                    chord_degree=chord_degree,
                    bar_start=bar_start,
                    seconds_per_beat=seconds_per_beat,
                    phrase=phrase,
                    group_id=group_id,
                    pattern_index=(bar_index + seed // 5) % len(MELODY_PATTERNS),
                    rng=rng,
                )
            )

        return sorted(notes, key=lambda note: (note.start, note.pitch, note.duration))

    def _build_bass(
        self,
        tonic_pc: int,
        mode: str,
        chord_degree: int,
        bar_start: float,
        seconds_per_beat: float,
        phrase: str,
        group_id: str,
        rng: Random,
    ) -> list[SourceNoteEvent]:
        root = degree_to_midi(tonic_pc, mode, chord_degree, 2)
        fifth = degree_to_midi(tonic_pc, mode, chord_degree + 4, 2)
        velocity = 0.68 + (rng.random() * 0.1)
        return [
            SourceNoteEvent(
                pitch=root,
                start=round(bar_start, 4),
                duration=round(2.0 * seconds_per_beat, 4),
                velocity=round(velocity, 3),
                role=SourceNoteRole.bass,
                hand_hint=HandAssignment.left,
                phrase=phrase,
                group_id=group_id,
                lane=root,
            ),
            SourceNoteEvent(
                pitch=fifth if rng.random() > 0.35 else root - 12,
                start=round(bar_start + (2.0 * seconds_per_beat), 4),
                duration=round(2.0 * seconds_per_beat, 4),
                velocity=round(velocity - 0.06, 3),
                role=SourceNoteRole.bass,
                hand_hint=HandAssignment.left,
                phrase=phrase,
                group_id=group_id,
                lane=fifth,
            ),
        ]

    def _build_harmony(
        self,
        tonic_pc: int,
        mode: str,
        chord_degree: int,
        bar_start: float,
        seconds_per_beat: float,
        phrase: str,
        group_id: str,
        include_seventh: bool,
    ) -> list[SourceNoteEvent]:
        chord = chord_tone_pitches(tonic_pc, mode, chord_degree, 4, include_seventh=include_seventh)
        notes: list[SourceNoteEvent] = []
        for beat_offset in (0.0, 2.0):
            for index, pitch in enumerate(chord[:3]):
                notes.append(
                    SourceNoteEvent(
                        pitch=pitch + (12 if index == 2 and beat_offset > 0 else 0),
                        start=round(bar_start + (beat_offset * seconds_per_beat), 4),
                        duration=round(2.0 * seconds_per_beat, 4),
                        velocity=round(0.52 + (0.04 * index), 3),
                        role=SourceNoteRole.harmony,
                        hand_hint=HandAssignment.right if pitch >= 60 else HandAssignment.left,
                        phrase=phrase,
                        group_id=group_id,
                        lane=pitch,
                    )
                )
        return notes

    def _build_texture(
        self,
        tonic_pc: int,
        mode: str,
        chord_degree: int,
        bar_start: float,
        seconds_per_beat: float,
        phrase: str,
        group_id: str,
        pattern_index: int,
    ) -> list[SourceNoteEvent]:
        chord = chord_tone_pitches(tonic_pc, mode, chord_degree, 4, include_seventh=False)
        pattern = TEXTURE_PATTERNS[pattern_index]
        notes: list[SourceNoteEvent] = []
        for step_index, pattern_value in enumerate(pattern):
            chord_index = pattern_value % len(chord)
            pitch = chord[chord_index] + (12 if step_index % 3 == 0 else 0)
            notes.append(
                SourceNoteEvent(
                    pitch=pitch,
                    start=round(bar_start + (step_index * 0.5 * seconds_per_beat), 4),
                    duration=round(0.42 * seconds_per_beat, 4),
                    velocity=0.46,
                    role=SourceNoteRole.texture,
                    hand_hint=HandAssignment.right,
                    phrase=phrase,
                    group_id=group_id,
                    lane=pitch,
                )
            )
        return notes

    def _build_melody(
        self,
        tonic_pc: int,
        mode: str,
        chord_degree: int,
        bar_start: float,
        seconds_per_beat: float,
        phrase: str,
        group_id: str,
        pattern_index: int,
        rng: Random,
    ) -> list[SourceNoteEvent]:
        pattern = MELODY_PATTERNS[pattern_index]
        notes: list[SourceNoteEvent] = []
        current_beat = 0.0
        register = 5 if rng.random() > 0.4 else 4

        for degree_offset, beat_length in pattern:
            pitch = degree_to_midi(tonic_pc, mode, chord_degree + degree_offset, register)
            if current_beat >= 4.0:
                break
            notes.append(
                SourceNoteEvent(
                    pitch=pitch + (12 if degree_offset >= 4 and register == 4 else 0),
                    start=round(bar_start + (current_beat * seconds_per_beat), 4),
                    duration=round(beat_length * seconds_per_beat, 4),
                    velocity=round(0.74 + (0.08 * rng.random()), 3),
                    role=SourceNoteRole.melody,
                    hand_hint=HandAssignment.right,
                    phrase=phrase,
                    group_id=group_id,
                    lane=pitch,
                )
            )
            current_beat += beat_length

        if current_beat < 4.0:
            pitch = degree_to_midi(tonic_pc, mode, chord_degree + 7, register)
            notes.append(
                SourceNoteEvent(
                    pitch=pitch,
                    start=round(bar_start + (current_beat * seconds_per_beat), 4),
                    duration=round((4.0 - current_beat) * seconds_per_beat, 4),
                    velocity=0.88,
                    role=SourceNoteRole.accent,
                    hand_hint=HandAssignment.right,
                    phrase=phrase,
                    group_id=group_id,
                    lane=pitch,
                )
            )

        return notes
