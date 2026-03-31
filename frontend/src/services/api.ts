import type {
  AnalyzeSongRequest,
  AnalyzeSongResponse,
  ArrangementDetail,
  ArrangementSummary,
  DeleteSongResponse,
  SongDetail,
  SongStatusResponse,
  SongSummary,
} from "@/types/song";

const API_BASE_URL = import.meta.env.VITE_API_URL ?? "/api";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData = init?.body instanceof FormData;
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: isFormData
      ? init?.headers
      : {
          "Content-Type": "application/json",
          ...(init?.headers ?? {}),
        },
    ...init,
  });

  if (!response.ok) {
    let detail = "Request failed.";
    try {
      const payload = (await response.json()) as { detail?: string };
      detail = payload.detail ?? detail;
    } catch {
      detail = response.statusText || detail;
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => request<{ status: string }>("/health"),
  listSongs: () => request<SongSummary[]>("/songs"),
  uploadMidi: (file: File, title?: string) => {
    const formData = new FormData();
    formData.append("file", file);
    if (title?.trim()) {
      formData.append("title", title.trim());
    }
    return request<AnalyzeSongResponse>("/songs/upload", {
      method: "POST",
      body: formData,
    });
  },
  analyzeSong: (payload: AnalyzeSongRequest) =>
    request<AnalyzeSongResponse>("/songs/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getSong: (songId: string) => request<SongDetail>(`/songs/${songId}`),
  getSongStatus: (songId: string) => request<SongStatusResponse>(`/songs/${songId}/status`),
  getSongLevels: (songId: string) => request<ArrangementSummary[]>(`/songs/${songId}/levels`),
  getSongLevel: (songId: string, level: string) => request<ArrangementDetail>(`/songs/${songId}/levels/${level}`),
  deleteSong: (songId: string) =>
    request<DeleteSongResponse>(`/songs/${songId}`, {
      method: "DELETE",
    }),
};
