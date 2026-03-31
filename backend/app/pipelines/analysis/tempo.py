from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from app.models.domain import AnalysisResult, IngestionResult, SectionDescriptor

KEYS = ["C", "D", "E", "F", "G", "A", "B", "C#", "D#", "F#", "G#", "A#"]
SECTION_COLORS = ["#7dd3fc", "#a78bfa", "#f9a8d4", "#facc15"]
SECTION_LABELS = ["Intro", "Verse", "Lift", "Chorus", "Bridge", "Finale"]


class TempoEstimator:
    def estimate(self, ingestion_result: IngestionResult) -> AnalysisResult:
        audio_path = Path(ingestion_result.audio_file_path) if ingestion_result.audio_file_path else None
        if audio_path and audio_path.exists():
            try:
                return self._estimate_from_audio(audio_path)
            except Exception:
                pass

        return self._estimate_fallback(ingestion_result)

    def _estimate_fallback(self, ingestion_result: IngestionResult) -> AnalysisResult:
        digest = int(sha256(ingestion_result.video_id.encode("utf-8")).hexdigest()[:12], 16)
        bpm = 84 + (digest % 48)
        mode = "major" if digest % 3 else "minor"
        tonic = KEYS[digest % len(KEYS)]
        key_signature = f"{tonic} {mode}"
        bars = max(16, round(ingestion_result.duration_seconds / (240.0 / bpm)))
        bars -= bars % 4
        bars = max(16, bars)
        total_duration = round(ingestion_result.duration_seconds or ((bars * 4 * 60) / bpm), 3)
        section_length = max(4, bars // 4)

        section_markers: list[SectionDescriptor] = []
        for index in range(4):
            label = ["Intro", "Verse", "Lift", "Finale"][index]
            start_bar = index * section_length
            if start_bar >= bars:
                break
            start_seconds = round((start_bar * 4 * 60) / bpm, 3)
            section_markers.append(
                SectionDescriptor(
                    label=label,
                    start_seconds=start_seconds,
                    color=SECTION_COLORS[index % len(SECTION_COLORS)],
                )
            )

        return AnalysisResult(
            bpm=bpm,
            key_signature=key_signature,
            tonic=tonic,
            mode=mode,
            time_signature="4/4",
            total_bars=bars,
            total_duration_seconds=total_duration,
            section_markers=section_markers,
            analysis_mode="deterministic-mock-analysis",
            beat_times=self._beat_grid(total_duration, bpm),
            bar_markers=self._bar_grid(total_duration, bpm),
        )

    def _estimate_from_audio(self, audio_path: Path) -> AnalysisResult:
        import numpy as np
        import librosa

        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        if y.size == 0:
            raise ValueError("Audio file could not be loaded.")

        total_duration = float(librosa.get_duration(y=y, sr=sr))
        harmonic, percussive = librosa.effects.hpss(y)
        onset_envelope = librosa.onset.onset_strength(y=percussive, sr=sr)
        tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onset_envelope, sr=sr, trim=False)
        tempo_value = float(np.atleast_1d(tempo)[0]) if np.size(tempo) else 0.0

        if not np.isfinite(tempo_value) or tempo_value < 45 or tempo_value > 220:
            tempo_curve = librosa.feature.tempo(onset_envelope=onset_envelope, sr=sr, aggregate=None)
            tempo_value = float(np.median(tempo_curve)) if tempo_curve.size else 96.0

        bpm = int(np.clip(round(tempo_value), 55, 180))
        beat_frames = np.asarray(beat_frames, dtype=int)
        if beat_frames.size < 8:
            beat_times = np.asarray(self._beat_grid(total_duration, bpm))
        else:
            beat_times = librosa.frames_to_time(beat_frames, sr=sr)

        beat_times = beat_times[(beat_times >= 0) & (beat_times <= total_duration + 1e-6)]
        chroma = librosa.feature.chroma_cqt(y=harmonic if np.any(harmonic) else y, sr=sr)
        tonic, mode = self._detect_key(chroma.mean(axis=1))
        section_markers = self._infer_sections(chroma, beat_frames, beat_times, total_duration)
        bar_markers = self._bar_grid(total_duration, bpm)
        total_bars = max(1, len(bar_markers) - 1)

        return AnalysisResult(
            bpm=bpm,
            key_signature=f"{tonic} {mode}",
            tonic=tonic,
            mode=mode,
            time_signature="4/4",
            total_bars=total_bars,
            total_duration_seconds=round(total_duration, 3),
            section_markers=section_markers,
            analysis_mode="audio-feature-analysis",
            beat_times=[round(float(value), 4) for value in beat_times.tolist()],
            bar_markers=[round(float(value), 4) for value in bar_markers],
        )

    def _detect_key(self, chroma_average) -> tuple[str, str]:
        import numpy as np

        major_profile = np.asarray([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
        minor_profile = np.asarray([6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

        chroma_vector = np.asarray(chroma_average, dtype=float)
        if chroma_vector.sum() <= 0:
            return "C", "major"
        chroma_vector /= chroma_vector.sum()

        best_score = float("-inf")
        best_key = ("C", "major")
        for index, tonic in enumerate(KEYS):
            major_score = float(np.dot(chroma_vector, np.roll(major_profile, index)))
            minor_score = float(np.dot(chroma_vector, np.roll(minor_profile, index)))
            if major_score > best_score:
                best_score = major_score
                best_key = (tonic, "major")
            if minor_score > best_score:
                best_score = minor_score
                best_key = (tonic, "minor")
        return best_key

    def _infer_sections(self, chroma, beat_frames, beat_times, total_duration: float) -> list[SectionDescriptor]:
        import numpy as np

        if len(beat_times) < 8:
            return self._fallback_sections(total_duration)

        beat_indices = [int(frame) for frame in beat_frames.tolist()] if getattr(beat_frames, "size", 0) else []
        beat_features: list[np.ndarray] = []
        for index, start_frame in enumerate(beat_indices):
            end_frame = beat_indices[index + 1] if index + 1 < len(beat_indices) else chroma.shape[1]
            segment = chroma[:, start_frame:end_frame]
            if segment.size == 0:
                beat_features.append(chroma[:, start_frame])
            else:
                beat_features.append(segment.mean(axis=1))

        if len(beat_features) < 4:
            return self._fallback_sections(total_duration)

        novelty = np.linalg.norm(np.diff(np.stack(beat_features, axis=1), axis=1), axis=0)
        section_target = max(3, min(6, int(total_duration // 50) + 2))
        min_spacing = max(4, len(beat_times) // max(4, section_target * 2))
        selected_indices = [0]

        for candidate in np.argsort(novelty)[::-1]:
            beat_index = int(candidate) + 1
            if beat_index <= 1 or beat_index >= len(beat_times) - 2:
                continue
            if all(abs(beat_index - existing) >= min_spacing for existing in selected_indices):
                selected_indices.append(beat_index)
            if len(selected_indices) >= section_target:
                break

        selected_indices = sorted(set(selected_indices))
        markers: list[SectionDescriptor] = []
        for index, beat_index in enumerate(selected_indices):
            if beat_index >= len(beat_times):
                continue
            markers.append(
                SectionDescriptor(
                    label=SECTION_LABELS[min(index, len(SECTION_LABELS) - 1)],
                    start_seconds=round(float(beat_times[beat_index]), 3),
                    color=SECTION_COLORS[index % len(SECTION_COLORS)],
                )
            )

        return markers or self._fallback_sections(total_duration)

    def _fallback_sections(self, total_duration: float) -> list[SectionDescriptor]:
        markers: list[SectionDescriptor] = []
        for index, ratio in enumerate((0.0, 0.25, 0.5, 0.75)):
            markers.append(
                SectionDescriptor(
                    label=SECTION_LABELS[min(index, len(SECTION_LABELS) - 1)],
                    start_seconds=round(total_duration * ratio, 3),
                    color=SECTION_COLORS[index % len(SECTION_COLORS)],
                )
            )
        return markers

    def _beat_grid(self, total_duration: float, bpm: int) -> list[float]:
        seconds_per_beat = 60.0 / max(1, bpm)
        beats = [0.0]
        current = seconds_per_beat
        while current <= total_duration + 1e-6:
            beats.append(round(current, 4))
            current += seconds_per_beat
        return beats

    def _bar_grid(self, total_duration: float, bpm: int) -> list[float]:
        seconds_per_bar = (4 * 60.0) / max(1, bpm)
        bars = [0.0]
        current = seconds_per_bar
        while current <= total_duration + 1e-6:
            bars.append(round(current, 4))
            current += seconds_per_bar
        if bars[-1] < total_duration:
            bars.append(round(total_duration, 4))
        return bars
