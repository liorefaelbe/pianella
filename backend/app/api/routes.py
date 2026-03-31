from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Request, UploadFile

from app.schemas.song import AnalyzeSongRequest, AnalyzeSongResponse, SongDetailSchema, SongStatusResponse, SongSummarySchema
from app.services.song_service import SongService

router = APIRouter()


def get_song_service(request: Request) -> SongService:
    return request.app.state.song_service


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/songs", response_model=list[SongSummarySchema])
def list_songs(request: Request) -> list[SongSummarySchema]:
    return get_song_service(request).list_songs()


@router.post("/songs/analyze", response_model=AnalyzeSongResponse, status_code=202)
def analyze_song(
    payload: AnalyzeSongRequest,
    request: Request,
    background_tasks: BackgroundTasks,
) -> AnalyzeSongResponse:
    service = get_song_service(request)
    response = service.create_song_job(payload)
    background_tasks.add_task(service.process_song, response.song_id)
    return response


@router.post("/songs/upload", response_model=AnalyzeSongResponse, status_code=202)
async def upload_song(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(None),
) -> AnalyzeSongResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Please choose a MIDI file to upload.")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded MIDI file is empty.")

    service = get_song_service(request)
    response = service.create_upload_job(file_name=file.filename, content=content, title=title)
    background_tasks.add_task(service.process_song, response.song_id)
    return response


@router.delete("/songs/{song_id}")
def delete_song(song_id: str, request: Request) -> dict[str, str | bool]:
    return get_song_service(request).delete_song(song_id)


@router.get("/songs/{song_id}", response_model=SongDetailSchema)
def get_song(song_id: str, request: Request) -> SongDetailSchema:
    return get_song_service(request).get_song(song_id)


@router.get("/songs/{song_id}/levels")
def get_song_levels(song_id: str, request: Request):
    return get_song_service(request).get_levels(song_id)


@router.get("/songs/{song_id}/levels/{level}")
def get_song_level(song_id: str, level: str, request: Request):
    return get_song_service(request).get_level(song_id, level)


@router.get("/songs/{song_id}/status", response_model=SongStatusResponse)
def get_song_status(song_id: str, request: Request) -> SongStatusResponse:
    return get_song_service(request).get_status(song_id)
