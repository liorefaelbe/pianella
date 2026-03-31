import { useEffect, useState } from "react";

import { api } from "@/services/api";
import type { SongStatusResponse } from "@/types/song";

interface UseSongStatusResult {
  data: SongStatusResponse | null;
  isLoading: boolean;
  error: string | null;
}

export function useSongStatus(songId: string | undefined): UseSongStatusResult {
  const [data, setData] = useState<SongStatusResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!songId) {
      setIsLoading(false);
      return undefined;
    }

    let cancelled = false;
    let timer: number | undefined;

    const poll = async () => {
      try {
        const next = await api.getSongStatus(songId);
        if (cancelled) {
          return;
        }
        setData(next);
        setError(null);
        setIsLoading(false);

        if (next.status.state === "processing") {
          timer = window.setTimeout(poll, 1200);
        }
      } catch (requestError) {
        if (cancelled) {
          return;
        }
        setError(requestError instanceof Error ? requestError.message : "Unable to load song status.");
        setIsLoading(false);
      }
    };

    void poll();

    return () => {
      cancelled = true;
      if (timer) {
        window.clearTimeout(timer);
      }
    };
  }, [songId]);

  return { data, isLoading, error };
}
