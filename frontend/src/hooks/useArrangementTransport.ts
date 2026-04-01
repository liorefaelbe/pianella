import { useEffect, useRef, useState } from "react";
import * as Tone from "tone";

import { PIANO_SAMPLE_BASE_URL, PIANO_SAMPLE_URLS } from "@/services/piano";
import type { NoteEvent, SoundMode } from "@/types/song";

interface UseArrangementTransportOptions {
  sourceAudioUrl?: string | null;
}

type SampleState = "loading" | "ready" | "error";

const LOOKAHEAD_SECONDS = 0.12;
const MIN_NOTE_DURATION_SECONDS = 0.14;
const SAMPLER_RELEASE_SECONDS = 2.3;

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function gainToDb(gain: number) {
  return 20 * Math.log10(Math.max(gain, 0.0001));
}

function findNextNoteIndex(notes: NoteEvent[], time: number): number {
  const index = notes.findIndex((note) => note.start + note.duration >= time);
  return index === -1 ? notes.length : index;
}

function getSoundModeVolume(mode: SoundMode) {
  if (mode === "blend") {
    return 0.78;
  }
  if (mode === "song") {
    return 1;
  }
  return 0;
}

export function useArrangementTransport(
  notes: NoteEvent[],
  duration: number,
  options: UseArrangementTransportOptions = {}
) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [volume, setVolumeState] = useState(0.88);
  const [soundMode, setSoundModeState] = useState<SoundMode>(options.sourceAudioUrl ? "song" : "piano");
  const [sampleState, setSampleState] = useState<SampleState>("loading");
  const [sampleError, setSampleError] = useState<string | null>(null);

  const samplerRef = useRef<Tone.Sampler | null>(null);
  const samplerVolumeRef = useRef<Tone.Volume | null>(null);
  const sourceAudioRef = useRef<HTMLAudioElement | null>(null);
  const rafRef = useRef<number | null>(null);
  const playingRef = useRef(false);
  const currentTimeRef = useRef(0);
  const speedRef = useRef(1);
  const volumeRef = useRef(0.88);
  const soundModeRef = useRef<SoundMode>(options.sourceAudioUrl ? "song" : "piano");
  const nextIndexRef = useRef(0);
  const scheduledIdsRef = useRef<Set<string>>(new Set());
  const playbackAnchorRef = useRef({
    songStartTime: 0,
    startedAtPerf: 0,
  });
  const sourceAudioStartedRef = useRef(false);
  const userSelectedSoundModeRef = useRef(false);

  const lessonLeadInSeconds =
    notes.length > 0
      ? notes.reduce((earliest, note) => Math.min(earliest, note.start), Number.POSITIVE_INFINITY)
      : 0;

  useEffect(() => {
    const outputVolume = new Tone.Volume(gainToDb(volumeRef.current));
    const limiter = new Tone.Limiter(-1.5).toDestination();
    outputVolume.connect(limiter);
    const reverb = new Tone.JCReverb(0.32);
    reverb.wet.value = 0.18;
    reverb.connect(outputVolume);

    const compressor = new Tone.Compressor({
      threshold: -20,
      ratio: 3,
      attack: 0.003,
      release: 0.22,
    });
    compressor.connect(reverb);

    const eq = new Tone.EQ3({
      low: 1.5,
      mid: 0.4,
      high: -2.2,
    });
    eq.connect(compressor);

    const filter = new Tone.Filter(6200, "lowpass");
    filter.connect(eq);

    const sampler = new Tone.Sampler({
      urls: PIANO_SAMPLE_URLS,
      baseUrl: PIANO_SAMPLE_BASE_URL,
      release: SAMPLER_RELEASE_SECONDS,
      attack: 0.004,
      onload: () => {
        sampler.volume.value = -6;
        setSampleState("ready");
        setSampleError(null);
      },
      onerror: () => {
        setSampleState("error");
        setSampleError("Piano samples could not be loaded.");
      },
    }).connect(filter);

    samplerRef.current = sampler;
    samplerVolumeRef.current = outputVolume;

    return () => {
      sampler.releaseAll();
      sampler.dispose();
      outputVolume.dispose();
      filter.dispose();
      eq.dispose();
      compressor.dispose();
      reverb.dispose();
      limiter.dispose();
      samplerRef.current = null;
      samplerVolumeRef.current = null;
    };
  }, []);

  useEffect(() => {
    const audio = options.sourceAudioUrl ? new Audio(options.sourceAudioUrl) : null;
    if (audio) {
      audio.preload = "auto";
      audio.crossOrigin = "anonymous";
      audio.playbackRate = speedRef.current;
      audio.volume = clamp(volumeRef.current * getSoundModeVolume(soundModeRef.current), 0, 1);
    }
    sourceAudioRef.current = audio;
    sourceAudioStartedRef.current = false;

    if (!options.sourceAudioUrl) {
      setSoundModeState("piano");
      soundModeRef.current = "piano";
      userSelectedSoundModeRef.current = false;
    } else if (!userSelectedSoundModeRef.current) {
      setSoundModeState("song");
      soundModeRef.current = "song";
    }

    return () => {
      if (audio) {
        audio.pause();
        audio.src = "";
      }
      sourceAudioRef.current = null;
      sourceAudioStartedRef.current = false;
    };
  }, [options.sourceAudioUrl]);

  useEffect(() => {
    currentTimeRef.current = currentTime;
  }, [currentTime]);

  useEffect(() => {
    speedRef.current = speed;
  }, [speed]);

  useEffect(() => {
    volumeRef.current = volume;
  }, [volume]);

  const usingSourceClock = () =>
    Boolean(
      sourceAudioRef.current &&
        soundModeRef.current !== "piano" &&
        sourceAudioStartedRef.current &&
        currentTimeRef.current >= lessonLeadInSeconds
    );

  const resetScheduler = (songTime: number) => {
    scheduledIdsRef.current.clear();
    nextIndexRef.current = findNextNoteIndex(notes, songTime);
    samplerRef.current?.releaseAll();
  };

  const anchorPlayback = (songTime: number) => {
    playbackAnchorRef.current = {
      songStartTime: songTime,
      startedAtPerf: performance.now(),
    };
  };

  const syncSourceAudio = (songTime: number, autoplay: boolean) => {
    const audio = sourceAudioRef.current;
    if (!audio) {
      return;
    }

    audio.playbackRate = speedRef.current;
    audio.volume = clamp(volumeRef.current * getSoundModeVolume(soundModeRef.current), 0, 1);

    if (soundModeRef.current === "piano" || songTime < lessonLeadInSeconds) {
      audio.pause();
      if (Math.abs(audio.currentTime) > 0.001) {
        audio.currentTime = 0;
      }
      sourceAudioStartedRef.current = false;
      return;
    }

    const targetTime = Math.max(0, songTime - lessonLeadInSeconds);
    if (Math.abs(audio.currentTime - targetTime) > 0.08) {
      audio.currentTime = targetTime;
    }

    if (!autoplay) {
      audio.pause();
      sourceAudioStartedRef.current = false;
      return;
    }

    sourceAudioStartedRef.current = true;
    void audio.play().catch(() => {
      sourceAudioStartedRef.current = false;
    });
  };

  useEffect(() => {
    soundModeRef.current = soundMode;
    const audio = sourceAudioRef.current;
    if (audio) {
      audio.volume = clamp(volumeRef.current * getSoundModeVolume(soundMode), 0, 1);
      audio.playbackRate = speedRef.current;
    }

    if (!playingRef.current) {
      return;
    }

    resetScheduler(currentTimeRef.current);

    if (soundMode === "piano") {
      syncSourceAudio(currentTimeRef.current, false);
      anchorPlayback(currentTimeRef.current);
      scheduleCarryNotes(currentTimeRef.current);
      scheduleAhead();
      return;
    }

    if (currentTimeRef.current < lessonLeadInSeconds) {
      syncSourceAudio(currentTimeRef.current, false);
      anchorPlayback(currentTimeRef.current);
      if (soundMode === "blend") {
        scheduleCarryNotes(currentTimeRef.current);
        scheduleAhead();
      }
      return;
    }

    syncSourceAudio(currentTimeRef.current, true);
    if (soundMode === "blend") {
      scheduleCarryNotes(currentTimeRef.current);
      scheduleAhead();
      return;
    }

    samplerRef.current?.releaseAll();
  }, [soundMode, lessonLeadInSeconds]);

  useEffect(() => {
    if (samplerVolumeRef.current) {
      samplerVolumeRef.current.volume.value = gainToDb(volume);
    }

    const audio = sourceAudioRef.current;
    if (audio) {
      audio.volume = clamp(volume * getSoundModeVolume(soundModeRef.current), 0, 1);
    }
  }, [volume]);

  useEffect(() => {
    playingRef.current = false;
    sourceAudioStartedRef.current = false;
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    samplerRef.current?.releaseAll();
    sourceAudioRef.current?.pause();
    scheduledIdsRef.current.clear();
    nextIndexRef.current = 0;
    currentTimeRef.current = 0;
    setCurrentTime(0);
    setIsPlaying(false);
  }, [notes, duration]);

  const scheduleNote = (note: NoteEvent, startOffsetSongSeconds: number, remainingSongDuration: number) => {
    if (soundModeRef.current === "song" || sampleState !== "ready") {
      return;
    }

    const sampler = samplerRef.current;
    if (!sampler || remainingSongDuration <= 0.02) {
      return;
    }

    let expressiveVelocity = note.velocity;
    if (note.hand === "left" || note.role === "bass" || note.role === "harmony" || note.role === "texture") {
      expressiveVelocity *= 0.76;
    } else {
      expressiveVelocity *= 1.03;
    }

    const attackTime = Tone.now() + Math.max(0, startOffsetSongSeconds / speedRef.current);
    const normalizedVelocity = clamp(0.18 + expressiveVelocity * 0.72, 0.16, 0.94);
    const durationWithSustain =
      Math.max(MIN_NOTE_DURATION_SECONDS, remainingSongDuration / speedRef.current) *
      (note.hand === "left" ? 1.12 : 1.06);

    sampler.triggerAttackRelease(note.noteName, durationWithSustain, attackTime, normalizedVelocity);
  };

  const scheduleCarryNotes = (songTime: number) => {
    const carryNotes = notes.filter((note) => note.start < songTime && note.start + note.duration > songTime);

    for (const note of carryNotes) {
      if (scheduledIdsRef.current.has(note.id)) {
        continue;
      }
      scheduledIdsRef.current.add(note.id);
      scheduleNote(note, 0, note.start + note.duration - songTime);
    }
  };

  const scheduleAhead = () => {
    const songTimeNow = currentTimeRef.current;
    const lookaheadWindow = LOOKAHEAD_SECONDS * speedRef.current;

    while (nextIndexRef.current < notes.length) {
      const note = notes[nextIndexRef.current];
      if (note.start > songTimeNow + lookaheadWindow) {
        break;
      }

      nextIndexRef.current += 1;
      if (scheduledIdsRef.current.has(note.id) || note.start + note.duration <= songTimeNow) {
        continue;
      }

      scheduledIdsRef.current.add(note.id);
      scheduleNote(note, Math.max(0, note.start - songTimeNow), note.duration);
    }
  };

  const pause = () => {
    playingRef.current = false;
    setIsPlaying(false);
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    samplerRef.current?.releaseAll();
    syncSourceAudio(currentTimeRef.current, false);
  };

  const tick = () => {
    if (!playingRef.current) {
      return;
    }

    const sourceAudio = sourceAudioRef.current;
    let nextTime = currentTimeRef.current;

    if (usingSourceClock() && sourceAudio) {
      const sourceDuration = Number.isFinite(sourceAudio.duration) ? sourceAudio.duration : 0;
      nextTime = Math.min(duration || lessonLeadInSeconds + sourceDuration, lessonLeadInSeconds + sourceAudio.currentTime);
      if (soundModeRef.current === "blend") {
        scheduleAhead();
      }
      if (sourceAudio.ended) {
        nextTime = duration || lessonLeadInSeconds + sourceDuration || nextTime;
      }
    } else {
      const elapsedSongSeconds =
        ((performance.now() - playbackAnchorRef.current.startedAtPerf) / 1000) * speedRef.current;
      nextTime = Math.min(duration, playbackAnchorRef.current.songStartTime + elapsedSongSeconds);
      if (soundModeRef.current !== "piano" && sourceAudio && nextTime >= lessonLeadInSeconds) {
        syncSourceAudio(nextTime, true);
      }
      scheduleAhead();
    }

    currentTimeRef.current = nextTime;
    setCurrentTime(nextTime);

    if ((duration > 0 && nextTime >= duration) || (usingSourceClock() && sourceAudio?.ended)) {
      pause();
      currentTimeRef.current = duration;
      setCurrentTime(duration);
      return;
    }

    rafRef.current = requestAnimationFrame(tick);
  };

  const play = async () => {
    if (playingRef.current || notes.length === 0) {
      return;
    }

    if (soundModeRef.current !== "song") {
      if (sampleState !== "ready") {
        return;
      }
      await Tone.start();
    }

    const resumeFrom = currentTimeRef.current >= duration ? 0 : currentTimeRef.current;
    currentTimeRef.current = resumeFrom;
    setCurrentTime(resumeFrom);
    resetScheduler(resumeFrom);

    if (soundModeRef.current !== "piano" && sourceAudioRef.current && resumeFrom >= lessonLeadInSeconds) {
      syncSourceAudio(resumeFrom, true);
      if (soundModeRef.current === "blend") {
        scheduleCarryNotes(resumeFrom);
        scheduleAhead();
      }
    } else {
      syncSourceAudio(resumeFrom, false);
      anchorPlayback(resumeFrom);
      scheduleCarryNotes(resumeFrom);
      scheduleAhead();
    }

    playingRef.current = true;
    setIsPlaying(true);
    rafRef.current = requestAnimationFrame(tick);
  };

  const seek = (nextTime: number) => {
    const clampedTime = clamp(nextTime, 0, duration);
    currentTimeRef.current = clampedTime;
    setCurrentTime(clampedTime);
    resetScheduler(clampedTime);
    syncSourceAudio(clampedTime, playingRef.current);

    if (playingRef.current) {
      if (soundModeRef.current === "piano" || clampedTime < lessonLeadInSeconds) {
        anchorPlayback(clampedTime);
      }
      if (soundModeRef.current !== "song") {
        scheduleCarryNotes(clampedTime);
        scheduleAhead();
      }
    }
  };

  const restart = () => {
    seek(0);
  };

  const updateSpeed = (nextSpeed: number) => {
    const normalized = clamp(nextSpeed, 0.5, 1.25);
    setSpeed(normalized);
    speedRef.current = normalized;

    const sourceAudio = sourceAudioRef.current;
    if (sourceAudio) {
      sourceAudio.playbackRate = normalized;
    }

    if (playingRef.current) {
      resetScheduler(currentTimeRef.current);
      syncSourceAudio(currentTimeRef.current, soundModeRef.current !== "piano" && currentTimeRef.current >= lessonLeadInSeconds);
      if (soundModeRef.current === "piano" || currentTimeRef.current < lessonLeadInSeconds) {
        anchorPlayback(currentTimeRef.current);
      }
      if (soundModeRef.current !== "song") {
        scheduleCarryNotes(currentTimeRef.current);
        scheduleAhead();
      }
    }
  };

  const setSoundMode = (nextMode: SoundMode) => {
    if (!options.sourceAudioUrl && nextMode !== "piano") {
      return;
    }
    userSelectedSoundModeRef.current = true;
    setSoundModeState(nextMode);
  };

  const updateVolume = (nextVolume: number) => {
    const normalized = clamp(nextVolume, 0, 1);
    setVolumeState(normalized);
    volumeRef.current = normalized;
  };

  const activePitches = notes
    .filter((note) => note.start <= currentTime && note.start + note.duration > currentTime)
    .map((note) => note.pitch);

  return {
    isPlaying,
    currentTime,
    duration,
    speed,
    volume,
    soundMode,
    sampleState,
    sampleError,
    activePitches,
    play,
    pause,
    restart,
    seek,
    setSpeed: updateSpeed,
    setVolume: updateVolume,
    setSoundMode,
    togglePlayback: async () => {
      if (playingRef.current) {
        pause();
        return;
      }
      await play();
    },
  };
}
