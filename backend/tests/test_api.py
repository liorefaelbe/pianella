from __future__ import annotations

from io import BytesIO
from pathlib import Path
from statistics import mean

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


def test_upload_midi_returns_song_with_three_levels(tmp_path: Path) -> None:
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
    level1_notes = level1_response.json()["notes"]
    assert level1_notes
    assert min(note["start"] for note in level1_notes) >= 5.0
    assert {note["hand"] for note in level1_notes} == {"left"}

    level_response = client.get(f"/api/songs/{song_id}/levels/level2")
    assert level_response.status_code == 200
    level2_notes = level_response.json()["notes"]
    assert level2_notes
    assert {"left", "right"} <= {note["hand"] for note in level2_notes}
    left_velocities = [note["velocity"] for note in level2_notes if note["hand"] == "left"]
    right_velocities = [note["velocity"] for note in level2_notes if note["hand"] == "right"]
    assert left_velocities
    assert right_velocities
    assert mean(left_velocities) < mean(right_velocities)

    level3_response = client.get(f"/api/songs/{song_id}/levels/level3")
    assert level3_response.status_code == 200
    assert len(level3_response.json()["notes"]) >= len(level2_notes)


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
