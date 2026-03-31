# pianella

A production-minded full-stack piano lesson app that accepts symbolic piano-ready input, generates progressively richer piano arrangements, and renders the result in a polished falling-notes player inspired by Synthesia-style experiences.

The current version prioritizes:

- visual quality
- smooth interaction
- clean architecture
- realistic extensibility
- local runnability

## What Changed In This Pass

- made the lesson screen much cleaner so the piano roll and keyboard dominate the viewport
- moved secondary lesson metadata into a hidden drawer
- rebuilt the landing page around a single, full-width MIDI-first flow
- added real MIDI upload processing as the primary lesson path
- improved the sampled piano playback chain so it sounds fuller and less synthetic
- kept YouTube available as a rough beta fallback instead of the main workflow
- kept Docker packaging so the stack still runs with one command

## Product Overview

The app now supports two input modes:

- MIDI upload for the best and most reliable piano lesson generation
- YouTube URL analysis as a secondary beta path

Both routes feed the same arrangement engine, which creates three piano levels and serves them to a React/Vite frontend with a fullscreen-capable piano-roll player and sampled piano playback.

This is intentionally not a throwaway demo:

- the backend is split into ingestion, parsing, analysis, transcription, arrangement, and export stages
- the frontend is typed end-to-end and organized around reusable player, piano, control, and feature modules
- the project ships with sample processed data in [`backend/data/songs/demo-neon-session.json`](/d:/lior/VSC/Projects/pianella/backend/data/songs/demo-neon-session.json)
- real MIDI parsing is supported through the upload API
- real audio extraction and analysis are supported when `yt-dlp` and ffmpeg are available
- fallback generation still exists so the app remains runnable when extraction is blocked

## Player Experience

The player now supports:

- a cleaner lesson-oriented layout with hidden secondary metadata
- fullscreen mode for focused practice
- full keyboard rendering
- falling-note piano roll
- transport controls for play, pause, restart, seek, and speed
- `piano` mode for sampled acoustic piano playback
- `song` mode for extracted source-audio playback
- `blend` mode for hearing the song together with the piano arrangement

## Tech Stack

- Frontend: React, TypeScript, Vite, Tailwind CSS
- Backend: Python, FastAPI, Pydantic
- Symbolic parsing: `mido`
- Audio analysis: `yt-dlp`, librosa, NumPy, SciPy, SoundFile
- Optional advanced transcription: `basic-pitch` in [`backend/requirements-advanced-transcription.txt`](/d:/lior/VSC/Projects/pianella/backend/requirements-advanced-transcription.txt)
- Playback: Tone.js sampler plus source-audio playback
- Persistence: local JSON song records
- Packaging: Docker, Docker Compose, nginx
- Testing: FastAPI `TestClient` API smoke tests

## Architecture

### Backend

- upload parsing lives under [`backend/app/pipelines/parsing`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/parsing)
- URL validation and ingestion live under [`backend/app/pipelines/ingestion`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/ingestion)
- tempo/key/section estimation lives under [`backend/app/pipelines/analysis`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/analysis)
- transcription abstraction lives under [`backend/app/pipelines/transcription`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/transcription)
- arrangement strategies live under [`backend/app/pipelines/arrangement`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/arrangement)
- export and API-ready serialization live under [`backend/app/pipelines/export`](/d:/lior/VSC/Projects/pianella/backend/app/pipelines/export)
- JSON persistence and orchestration live under [`backend/app/services`](/d:/lior/VSC/Projects/pianella/backend/app/services)

### Frontend

- routing and app shell live under [`frontend/src/app`](/d:/lior/VSC/Projects/pianella/frontend/src/app)
- pages live under [`frontend/src/pages`](/d:/lior/VSC/Projects/pianella/frontend/src/pages)
- the visualizer lives under [`frontend/src/components/piano`](/d:/lior/VSC/Projects/pianella/frontend/src/components/piano)
- transport and level switching live under [`frontend/src/components/controls`](/d:/lior/VSC/Projects/pianella/frontend/src/components/controls)
- timeline UI lives under [`frontend/src/components/timeline`](/d:/lior/VSC/Projects/pianella/frontend/src/components/timeline)
- API integration and playback hooks live under [`frontend/src/services`](/d:/lior/VSC/Projects/pianella/frontend/src/services) and [`frontend/src/hooks`](/d:/lior/VSC/Projects/pianella/frontend/src/hooks)

## Folder Structure

```text
pianella/
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
      pipelines/
        ingestion/
        analysis/
        transcription/
        arrangement/
        export/
      utils/
    data/
      songs/
    tests/
  frontend/
    src/
      app/
      pages/
      components/
        piano/
        player/
        controls/
        timeline/
        common/
      features/
        submit-song/
        song-browser/
        arrangement-viewer/
      services/
      hooks/
      utils/
      types/
```

## How It Works

1. The user either uploads a MIDI file or pastes a YouTube URL.
2. `POST /api/songs/upload` handles symbolic MIDI parsing, while `POST /api/songs/analyze` handles the YouTube beta flow.
3. The MIDI path extracts note timing directly from the file and normalizes it into a shared piano note graph.
4. The YouTube path validates the URL, fetches metadata, downloads source audio when available, and runs the audio analysis/transcription abstraction.
5. The arrangement stage creates:
   - `level1`: simplified melody-forward arrangement
   - `level2`: balanced harmony/rhythm arrangement
   - `level3`: fullest arrangement with denser voicing
6. The export stage writes a JSON song record.
7. The frontend loads the level payload and drives:
   - piano-roll canvas rendering
   - keyboard highlighting
   - transport controls
   - piano / song / blend playback modes
   - fullscreen learning mode

## Arrangement Strategy Notes

The three levels are not random note deletion:

- `Level 1` keeps the lead line, reduces rhythmic density, collapses harmony to shells, and simplifies the left hand.
- `Level 2` restores fuller harmony, more rhythm detail, alternating bass support, and selected texture notes.
- `Level 3` keeps the full source graph and adds stronger octave/voicing reinforcement where musically useful.

## Setup

### One-command Docker Run

```powershell
docker compose up --build
```

Then open `http://localhost:8090`.

This path is the recommended way to run the stable real-analysis stack because the containers include ffmpeg and the Python audio-analysis dependencies without the optional heavyweight ML extras.

By default, Docker exposes:

- frontend: `http://localhost:8090`
- backend API: `http://localhost:8010`

The backend host port intentionally defaults to `8010` to avoid common collisions with tools already using `8000`. You can override it with `PIANELLA_BACKEND_HOST_PORT`.

To stop it:

```powershell
docker compose down
```

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Environment options are documented in [`backend/.env.example`](/d:/lior/VSC/Projects/pianella/backend/.env.example).

Important runtime notes:

- real source-audio extraction needs `yt-dlp` and ffmpeg
- real audio-feature analysis needs the Python audio stack from [`backend/requirements.txt`](/d:/lior/VSC/Projects/pianella/backend/requirements.txt)
- optional `basic-pitch` transcription now lives in [`backend/requirements-advanced-transcription.txt`](/d:/lior/VSC/Projects/pianella/backend/requirements-advanced-transcription.txt) because it needs a narrower Python/TensorFlow combination than the default Docker image
- Docker is the easiest way to satisfy those requirements consistently

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Environment options are documented in [`frontend/.env.example`](/d:/lior/VSC/Projects/pianella/frontend/.env.example).

Frontend default URL: `http://localhost:5173`

Backend default URL: `http://localhost:8000`

Docker backend default URL: `http://localhost:8010`

## Run Instructions

1. Start the backend server from the `backend` directory.
2. Start the frontend dev server from the `frontend` directory.
3. Open `http://localhost:5173`.
4. Either:
   - open the seeded demo song from the recent songs panel
   - or paste a YouTube URL and let the backend extract and analyze a new song

## Data Output

Generated assets are stored under:

- song records: [`backend/data/songs`](/d:/lior/VSC/Projects/pianella/backend/data/songs)
- extracted audio: [`backend/data/audio`](/d:/lior/VSC/Projects/pianella/backend/data/audio)

## API Overview

- `GET /api/health`
- `GET /api/songs`
- `POST /api/songs/analyze`
- `GET /api/songs/{songId}`
- `GET /api/songs/{songId}/levels`
- `GET /api/songs/{songId}/levels/{level}`
- `GET /api/songs/{songId}/status`

### Example Analyze Request

```json
{
  "youtubeUrl": "https://www.youtube.com/watch?v=Qm4l6Y8mZ2A"
}
```

### Example Analyze Response

```json
{
  "songId": "song-123abc456def",
  "title": "Echo Session",
  "status": "processing"
}
```

## Current Limitations

- Real extraction depends on YouTube availability plus `yt-dlp` and ffmpeg being present. The Docker path is configured for this.
- The audio-driven transcription is heuristic, so dense mixes and heavily layered tracks can still produce imperfect piano reductions.
- Optional ML transcription is separated from the default Docker path to keep builds reliable; the default container uses the stable audio-feature pipeline.
- The seeded demo song is still local sample data and does not include source audio.
- The system is more realistic now, but it still does not guarantee a studio-accurate piano transcription of every song.

## Verification Notes

Completed in this workspace:

- backend Python syntax check with `python -m compileall backend\app`
- frontend production build with `npm run build`
- Docker image build with `docker compose build`
- Docker runtime validation with `docker compose up -d`
- live checks against `http://localhost:8010/api/health` and `http://localhost:8090`
- generated sample song JSON written to [`backend/data/songs/demo-neon-session.json`](/d:/lior/VSC/Projects/pianella/backend/data/songs/demo-neon-session.json)

Blocked by environment:

- `pytest` was not installed initially
- FastAPI `TestClient` endpoint execution also needed `httpx`, so `httpx` was added to [`backend/requirements.txt`](/d:/lior/VSC/Projects/pianella/backend/requirements.txt)

## Future Improvements

- cache extracted audio and reuse intermediate analysis artifacts
- improve melody extraction and chord inference for dense commercial mixes
- persist jobs and songs in PostgreSQL
- add waveform overlays and source-audio sync
- support MIDI export and downloadable arrangements
- add websockets or SSE for live backend progress updates
- improve arrangement intelligence with voicing rules and phrase-aware simplification
