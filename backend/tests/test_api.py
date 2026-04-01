from __future__ import annotations

from io import BytesIO
from pathlib import Path
from fastapi.testclient import TestClient
from mido import Message, MidiFile, MidiTrack, MetaMessage

from app.core.config import Settings
from app.main import build_app


def create_test_client(tmp_path: Path) -> TestClient:
    data_dir = tmp_path / "data"
    settings = Settings(
        data_dir=data_dir,
        songs_dir=data_dir / "songs",
        audio_dir=data_dir / "audio",
        uploads_dir=data_dir / "uploads",
        stage_latency_seconds=0.0,
        seed_demo_song=False,
    )
    app = build_app(settings)
    return TestClient(app)


def test_health_endpoint(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_song_returns_song_with_three_levels(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    analyze_response = client.post(
        "/api/songs/analyze",
        json={"youtubeUrl": "https://www.youtube.com/watch?v=Qm4l6Y8mZ2A"},
    )
    assert analyze_response.status_code == 202

    payload = analyze_response.json()
    song_id = payload["songId"]

    status_response = client.get(f"/api/songs/{song_id}/status")
    assert status_response.status_code == 200
    assert status_response.json()["status"]["state"] == "completed"

    song_response = client.get(f"/api/songs/{song_id}")
    assert song_response.status_code == 200
    song_payload = song_response.json()
    assert song_payload["metadata"]["title"]
    assert len(song_payload["levels"]) == 3

    level_response = client.get(f"/api/songs/{song_id}/levels/level3")
    assert level_response.status_code == 200
    level_payload = level_response.json()
    assert level_payload["level"] == "level3"
    assert len(level_payload["notes"]) > 0
    assert min(note["start"] for note in level_payload["notes"]) >= 5.0


def test_upload_midi_returns_three_midi_lesson_variants(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    midi = MidiFile()
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(MetaMessage("set_tempo", tempo=500000, time=0))
    track.append(Message("note_on", note=48, velocity=76, time=0))
    track.append(Message("note_on", note=52, velocity=72, time=0))
    track.append(Message("note_on", note=55, velocity=72, time=0))
    track.append(Message("note_on", note=72, velocity=102, time=0))
    track.append(Message("note_off", note=72, velocity=0, time=480))
    track.append(Message("note_on", note=74, velocity=98, time=0))
    track.append(Message("note_off", note=74, velocity=0, time=480))
    track.append(Message("note_off", note=48, velocity=0, time=0))
    track.append(Message("note_off", note=52, velocity=0, time=0))
    track.append(Message("note_off", note=55, velocity=0, time=0))
    track.append(Message("note_on", note=43, velocity=80, time=0))
    track.append(Message("note_on", note=47, velocity=74, time=0))
    track.append(Message("note_on", note=50, velocity=74, time=0))
    track.append(Message("note_on", note=79, velocity=104, time=0))
    track.append(Message("note_off", note=79, velocity=0, time=480))
    track.append(Message("note_on", note=77, velocity=96, time=0))
    track.append(Message("note_off", note=77, velocity=0, time=480))
    track.append(Message("note_off", note=43, velocity=0, time=0))
    track.append(Message("note_off", note=47, velocity=0, time=0))
    track.append(Message("note_off", note=50, velocity=0, time=0))
    buffer = BytesIO()
    midi.save(file=buffer)
    buffer.seek(0)

    upload_response = client.post(
        "/api/songs/upload",
        data={"title": "Moonlight Warmup"},
        files={"file": ("simple.mid", buffer.getvalue(), "audio/midi")},
    )
    assert upload_response.status_code == 202

    payload = upload_response.json()
    song_id = payload["songId"]
    assert payload["title"] == "Moonlight Warmup"

    status_response = client.get(f"/api/songs/{song_id}/status")
    assert status_response.status_code == 200
    assert status_response.json()["status"]["state"] == "completed"

    song_response = client.get(f"/api/songs/{song_id}")
    assert song_response.status_code == 200
    song_payload = song_response.json()
    assert song_payload["sourceType"] == "midi"
    assert song_payload["metadata"]["sourceType"] == "midi"
    assert song_payload["metadata"]["title"] == "Moonlight Warmup"
    assert len(song_payload["levels"]) == 3

    level1_response = client.get(f"/api/songs/{song_id}/levels/level1")
    assert level1_response.status_code == 200
    level1_payload = level1_response.json()
    level1_notes = level1_payload["notes"]
    assert level1_notes
    assert level1_payload["label"] == "Original"
    assert min(note["start"] for note in level1_notes) == 0.0
    assert {"left", "right"} <= {note["hand"] for note in level1_notes}

    level2_response = client.get(f"/api/songs/{song_id}/levels/level2")
    assert level2_response.status_code == 200
    level2_payload = level2_response.json()
    level2_notes = level2_payload["notes"]
    assert level2_payload["label"] == "Chords"
    assert {note["hand"] for note in level2_notes} == {"left"}

    level3_response = client.get(f"/api/songs/{song_id}/levels/level3")
    assert level3_response.status_code == 200
    level3_payload = level3_response.json()
    level3_notes = level3_payload["notes"]
    assert level3_payload["label"] == "Simple Piano"
    assert {"left", "right"} <= {note["hand"] for note in level3_notes}
    assert len(level2_notes) < len(level1_notes)
    assert len(level3_notes) <= len(level1_notes)


def test_delete_song_removes_record(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    analyze_response = client.post(
        "/api/songs/analyze",
        json={"youtubeUrl": "https://www.youtube.com/watch?v=Qm4l6Y8mZ2A"},
    )
    assert analyze_response.status_code == 202
    song_id = analyze_response.json()["songId"]

    delete_response = client.delete(f"/api/songs/{song_id}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"songId": song_id, "deleted": True}

    missing_response = client.get(f"/api/songs/{song_id}")
    assert missing_response.status_code == 404


def test_midi_accompaniment_simplifies_broken_chords_into_fewer_entries(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    midi = MidiFile()
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(MetaMessage("set_tempo", tempo=500000, time=0))

    left_pattern = [48, 52, 55, 52, 43, 47, 50, 47]
    right_pattern = [(72, 960), (74, 960)]

    pending_time = 0
    for index, pitch in enumerate(left_pattern):
        track.append(Message("note_on", note=pitch, velocity=70, time=pending_time))
        track.append(Message("note_off", note=pitch, velocity=0, time=240))
        pending_time = 0
        if index in {0, 4}:
            melody_pitch, melody_duration = right_pattern[0 if index == 0 else 1]
            track.append(Message("note_on", note=melody_pitch, velocity=100, time=0))
            track.append(Message("note_off", note=melody_pitch, velocity=0, time=melody_duration))

    buffer = BytesIO()
    midi.save(file=buffer)
    buffer.seek(0)

    upload_response = client.post(
        "/api/songs/upload",
        data={"title": "Broken Chords"},
        files={"file": ("broken.mid", buffer.getvalue(), "audio/midi")},
    )
    assert upload_response.status_code == 202
    song_id = upload_response.json()["songId"]

    level2_response = client.get(f"/api/songs/{song_id}/levels/level2")
    assert level2_response.status_code == 200
    level2_notes = level2_response.json()["notes"]
    unique_starts = sorted({note["start"] for note in level2_notes})

    assert level2_notes
    assert len(level2_notes) < len(left_pattern)
    assert len(unique_starts) < len(left_pattern)
    assert 0.0 in unique_starts
    assert {note["hand"] for note in level2_notes} == {"left"}

    level3_response = client.get(f"/api/songs/{song_id}/levels/level3")
    assert level3_response.status_code == 200
    level3_notes = level3_response.json()["notes"]
    assert any(note["hand"] == "right" for note in level3_notes)


def test_repeated_melody_notes_are_not_merged_into_one_long_note(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    midi = MidiFile()
    track = MidiTrack()
    midi.tracks.append(track)
    track.append(MetaMessage("set_tempo", tempo=500000, time=0))
    track.append(Message("note_on", note=48, velocity=78, time=0))
    track.append(Message("note_on", note=52, velocity=72, time=0))
    track.append(Message("note_off", note=48, velocity=0, time=1920))
    track.append(Message("note_off", note=52, velocity=0, time=0))

    for index in range(8):
        track.append(Message("note_on", note=72, velocity=102, time=0 if index == 0 else 0))
        track.append(Message("note_off", note=72, velocity=0, time=240))

    buffer = BytesIO()
    midi.save(file=buffer)
    buffer.seek(0)

    upload_response = client.post(
        "/api/songs/upload",
        data={"title": "Repeated Melody"},
        files={"file": ("repeat.mid", buffer.getvalue(), "audio/midi")},
    )
    assert upload_response.status_code == 202
    song_id = upload_response.json()["songId"]

    level3_response = client.get(f"/api/songs/{song_id}/levels/level3")
    assert level3_response.status_code == 200
    right_hand_notes = [note for note in level3_response.json()["notes"] if note["hand"] == "right"]
    unique_starts = {note["start"] for note in right_hand_notes}

    assert len(unique_starts) >= 4


def test_original_midi_ignores_percussion_track(tmp_path: Path) -> None:
    client = create_test_client(tmp_path)

    midi = MidiFile()

    melody_track = MidiTrack()
    melody_track.append(MetaMessage("track_name", name="Right Hand", time=0))
    melody_track.append(MetaMessage("set_tempo", tempo=500000, time=0))
    melody_track.append(Message("note_on", note=72, velocity=100, time=0, channel=0))
    melody_track.append(Message("note_off", note=72, velocity=0, time=480, channel=0))
    melody_track.append(Message("note_on", note=74, velocity=100, time=0, channel=0))
    melody_track.append(Message("note_off", note=74, velocity=0, time=480, channel=0))
    midi.tracks.append(melody_track)

    left_track = MidiTrack()
    left_track.append(MetaMessage("track_name", name="Left Hand", time=0))
    left_track.append(Message("note_on", note=48, velocity=78, time=0, channel=1))
    left_track.append(Message("note_on", note=52, velocity=72, time=0, channel=1))
    left_track.append(Message("note_on", note=55, velocity=72, time=0, channel=1))
    left_track.append(Message("note_off", note=48, velocity=0, time=960, channel=1))
    left_track.append(Message("note_off", note=52, velocity=0, time=0, channel=1))
    left_track.append(Message("note_off", note=55, velocity=0, time=0, channel=1))
    midi.tracks.append(left_track)

    drums = MidiTrack()
    drums.append(MetaMessage("track_name", name="Drums", time=0))
    for _ in range(8):
        drums.append(Message("note_on", note=36, velocity=120, time=0, channel=9))
        drums.append(Message("note_off", note=36, velocity=0, time=120, channel=9))
        drums.append(Message("note_on", note=42, velocity=100, time=0, channel=9))
        drums.append(Message("note_off", note=42, velocity=0, time=120, channel=9))
    midi.tracks.append(drums)

    buffer = BytesIO()
    midi.save(file=buffer)
    buffer.seek(0)

    upload_response = client.post(
        "/api/songs/upload",
        data={"title": "Percussion Filter"},
        files={"file": ("percussion.mid", buffer.getvalue(), "audio/midi")},
    )
    assert upload_response.status_code == 202
    song_id = upload_response.json()["songId"]

    level1_response = client.get(f"/api/songs/{song_id}/levels/level1")
    assert level1_response.status_code == 200
    original_notes = level1_response.json()["notes"]

    assert original_notes
    assert all(note["pitch"] not in {36, 42} for note in original_notes)
