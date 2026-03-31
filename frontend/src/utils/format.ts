import type { ProcessingStage } from "@/types/song";

export function formatTime(value: number): string {
  const safeValue = Math.max(0, Math.floor(value));
  const minutes = Math.floor(safeValue / 60);
  const seconds = safeValue % 60;
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

export function formatRelativeDate(value: string): string {
  const date = new Date(value);
  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export function titleCaseStage(stage: ProcessingStage): string {
  return stage.replace(/(^\w|-\w)/g, (segment) => segment.replace("-", " ").toUpperCase());
}
