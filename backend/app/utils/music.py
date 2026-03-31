from __future__ import annotations

from collections.abc import Iterable
from math import pow

from app.models.enums import HandAssignment

NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_NAME_TO_PC = {name: index for index, name in enumerate(NOTE_NAMES_SHARP)}
MAJOR_SCALE = [0, 2, 4, 5, 7, 9, 11]
MINOR_SCALE = [0, 2, 3, 5, 7, 8, 10]


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def midi_to_note_name(pitch: int) -> str:
    octave = (pitch // 12) - 1
    return f"{NOTE_NAMES_SHARP[pitch % 12]}{octave}"


def midi_to_frequency(pitch: int) -> float:
    return 440.0 * pow(2.0, (pitch - 69) / 12.0)


def choose_hand_for_pitch(pitch: int) -> HandAssignment:
    return HandAssignment.left if pitch < 60 else HandAssignment.right


def quantize(value: float, step: float) -> float:
    if step <= 0:
        return value
    return round(value / step) * step


def scale_for_mode(mode: str) -> list[int]:
    return MAJOR_SCALE if mode.lower() == "major" else MINOR_SCALE


def degree_to_midi(tonic_pc: int, mode: str, degree: int, octave: int) -> int:
    scale = scale_for_mode(mode)
    octave_offset, scale_index = divmod(degree, len(scale))
    base_pitch = (octave + 1) * 12 + tonic_pc
    return base_pitch + scale[scale_index] + (octave_offset * 12)


def chord_tone_pitches(tonic_pc: int, mode: str, chord_degree: int, octave: int, include_seventh: bool = False) -> list[int]:
    chord_degrees = [chord_degree, chord_degree + 2, chord_degree + 4]
    if include_seventh:
        chord_degrees.append(chord_degree + 6)
    return [degree_to_midi(tonic_pc, mode, degree, octave) for degree in chord_degrees]


def max_polyphony(notes: Iterable[object]) -> int:
    events: list[tuple[float, int]] = []
    for note in notes:
        start = float(getattr(note, "start"))
        end = start + float(getattr(note, "duration"))
        events.append((start, 1))
        events.append((end, -1))

    active = 0
    highest = 0
    for _, delta in sorted(events, key=lambda item: (item[0], item[1])):
        active += delta
        highest = max(highest, active)
    return highest


def average_velocity(notes: Iterable[object]) -> float:
    values = [float(getattr(note, "velocity")) for note in notes]
    if not values:
        return 0.0
    return sum(values) / len(values)
