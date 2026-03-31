export type ProcessingState = "processing" | "completed" | "failed";
export type ProcessingStage =
  | "queued"
  | "upload"
  | "ingestion"
  | "parsing"
  | "analysis"
  | "transcription"
  | "arrangement"
  | "export"
  | "completed"
  | "failed";
export type ArrangementLevel = "level1" | "level2" | "level3";
export type HandAssignment = "left" | "right";
export type SourceNoteRole = "melody" | "harmony" | "bass" | "texture" | "accent";
export type SoundMode = "piano" | "song" | "blend";
export type InputSourceType = "youtube" | "midi";

export interface AnalyzeSongRequest {
  youtubeUrl: string;
}

export interface AnalyzeSongResponse {
  songId: string;
  title: string;
  status: ProcessingState;
}

export interface DeleteSongResponse {
  songId: string;
  deleted: boolean;
}

export interface ProcessingStatus {
  state: ProcessingState;
  stage: ProcessingStage;
  progress: number;
  message: string;
  errorMessage?: string | null;
}

export interface SongSectionMarker {
  label: string;
  startSeconds: number;
  color: string;
}

export interface SongAnalysis {
  bpm: number;
  keySignature: string;
  tonic: string;
  mode: string;
  timeSignature: string;
  totalBars: number;
  totalDurationSeconds: number;
  analysisMode: string;
  sectionMarkers: SongSectionMarker[];
}

export interface SongMetadata {
  title: string;
  artistName: string;
  durationSeconds: number;
  sourceType: InputSourceType;
  sourceLabel: string;
  originalFileName?: string | null;
  thumbnailUrl?: string | null;
  audioMode: string;
  sourceMode: string;
  sourceAudioUrl?: string | null;
  hasSourceAudio: boolean;
}

export interface NoteEvent {
  id: string;
  pitch: number;
  noteName: string;
  start: number;
  duration: number;
  velocity: number;
  hand: HandAssignment;
  lane: number;
  role: SourceNoteRole;
  color: string;
}

export interface VisualNoteModel extends NoteEvent {
  x: number;
  width: number;
  y: number;
  height: number;
  active: boolean;
}

export interface ArrangementSummary {
  level: ArrangementLevel;
  label: string;
  difficulty: string;
  description: string;
  noteCount: number;
  durationSeconds: number;
  maxPolyphony: number;
  averageVelocity: number;
  accentColor: string;
}

export interface ArrangementDetail extends ArrangementSummary {
  notes: NoteEvent[];
  sectionMarkers: SongSectionMarker[];
}

export interface SongSummary {
  songId: string;
  youtubeUrl?: string | null;
  sourceType: InputSourceType;
  sourceLabel: string;
  title: string;
  artistName: string;
  status: ProcessingStatus;
  durationSeconds: number;
  thumbnailUrl?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface SongDetail {
  songId: string;
  youtubeUrl?: string | null;
  sourceType: InputSourceType;
  sourceFileName?: string | null;
  metadata: SongMetadata;
  status: ProcessingStatus;
  analysis?: SongAnalysis | null;
  levels: ArrangementSummary[];
  createdAt: string;
  updatedAt: string;
}

export interface SongStatusResponse {
  songId: string;
  title: string;
  status: ProcessingStatus;
}

export interface PlaybackState {
  isPlaying: boolean;
  currentTime: number;
  duration: number;
  speed: number;
  activePitches: number[];
  soundMode: SoundMode;
}
