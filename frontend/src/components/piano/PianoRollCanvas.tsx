import { useEffect, useRef, useState } from "react";

import type { NoteEvent, SongSectionMarker } from "@/types/song";
import { buildPianoLayout, getPitchFrame } from "@/utils/music";

interface PianoRollCanvasProps {
  notes: NoteEvent[];
  currentTime: number;
  duration: number;
  sectionMarkers: SongSectionMarker[];
  heightClassName?: string;
}

const layout = buildPianoLayout();

function roundedRect(
  context: CanvasRenderingContext2D,
  x: number,
  y: number,
  width: number,
  height: number,
  radius: number
) {
  context.beginPath();
  context.moveTo(x + radius, y);
  context.arcTo(x + width, y, x + width, y + height, radius);
  context.arcTo(x + width, y + height, x, y + height, radius);
  context.arcTo(x, y + height, x, y, radius);
  context.arcTo(x, y, x + width, y, radius);
  context.closePath();
}

export function PianoRollCanvas({
  notes,
  currentTime,
  duration,
  sectionMarkers,
  heightClassName = "h-[420px]",
}: PianoRollCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    if (!containerRef.current) {
      return undefined;
    }

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      setSize({
        width: entry.contentRect.width,
        height: entry.contentRect.height,
      });
    });

    observer.observe(containerRef.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !size.width || !size.height) {
      return;
    }

    const context = canvas.getContext("2d");
    if (!context) {
      return;
    }

    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(size.width * dpr);
    canvas.height = Math.floor(size.height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    context.clearRect(0, 0, size.width, size.height);

    const strikeY = size.height - 22;
    const pixelsPerSecond = Math.max(70, size.height / 7.6);

    const background = context.createLinearGradient(0, 0, 0, size.height);
    background.addColorStop(0, "rgba(8, 14, 30, 0.95)");
    background.addColorStop(0.6, "rgba(10, 16, 28, 0.86)");
    background.addColorStop(1, "rgba(4, 7, 14, 0.98)");
    context.fillStyle = background;
    context.fillRect(0, 0, size.width, size.height);

    for (const key of layout.filter((item) => !item.isBlack)) {
      context.fillStyle = key.midi % 12 === 0 ? "rgba(148, 163, 184, 0.12)" : "rgba(148, 163, 184, 0.05)";
      context.fillRect(key.left * size.width, 0, 1, size.height);
    }

    context.strokeStyle = "rgba(255,255,255,0.06)";
    context.lineWidth = 1;
    for (let row = 0; row < 10; row += 1) {
      const y = row * (size.height / 10);
      context.beginPath();
      context.moveTo(0, y);
      context.lineTo(size.width, y);
      context.stroke();
    }

    for (const marker of sectionMarkers) {
      const markerY = strikeY - (marker.startSeconds - currentTime) * pixelsPerSecond;
      if (markerY < 0 || markerY > size.height) {
        continue;
      }
      context.strokeStyle = `${marker.color}66`;
      context.lineWidth = 1;
      context.beginPath();
      context.moveTo(0, markerY);
      context.lineTo(size.width, markerY);
      context.stroke();
      context.fillStyle = marker.color;
      context.font = "12px IBM Plex Sans";
      context.fillText(marker.label.toUpperCase(), 12, Math.max(18, markerY - 6));
    }

    for (const note of notes) {
      const bottomY = strikeY - (note.start - currentTime) * pixelsPerSecond;
      const topY = bottomY - note.duration * pixelsPerSecond;

      if (bottomY < 0 || topY > size.height) {
        continue;
      }

      const { x, width } = getPitchFrame(layout, note.pitch, size.width);
      const noteWidth = Math.max(4, width - 3);
      const noteX = x + 1.5;
      const rawNoteHeight = bottomY - topY;
      const noteHeight = Math.max(6, rawNoteHeight);
      const drawTopY = bottomY - noteHeight;
      const compactNote = rawNoteHeight < 10;
      const active = currentTime >= note.start && currentTime < note.start + note.duration;
      const noteRadius = compactNote ? 2 : Math.min(9, noteWidth / 2, noteHeight / 2);

      context.shadowColor = active ? note.color : "transparent";
      context.shadowBlur = active && !compactNote ? 24 : 0;
      roundedRect(context, noteX, drawTopY, noteWidth, noteHeight, noteRadius);

      if (compactNote) {
        context.fillStyle = active ? note.color : `${note.color}dd`;
      } else {
        const fill = context.createLinearGradient(noteX, drawTopY, noteX, bottomY);
        fill.addColorStop(0, active ? `${note.color}` : `${note.color}ee`);
        fill.addColorStop(1, active ? "rgba(255,255,255,0.95)" : `${note.color}66`);
        context.fillStyle = fill;
      }
      context.fill();
    }

    context.shadowBlur = 0;
    const strikeGradient = context.createLinearGradient(0, strikeY - 6, 0, strikeY + 6);
    strikeGradient.addColorStop(0, "rgba(255,255,255,0)");
    strikeGradient.addColorStop(0.5, "rgba(255,255,255,0.95)");
    strikeGradient.addColorStop(1, "rgba(56,189,248,0.18)");
    context.fillStyle = strikeGradient;
    context.fillRect(0, strikeY - 2, size.width, 4);

    const vignette = context.createLinearGradient(0, 0, 0, size.height);
    vignette.addColorStop(0, "rgba(5, 8, 22, 0.85)");
    vignette.addColorStop(0.18, "rgba(5, 8, 22, 0)");
    vignette.addColorStop(0.82, "rgba(5, 8, 22, 0)");
    vignette.addColorStop(1, "rgba(5, 8, 22, 0.92)");
    context.fillStyle = vignette;
    context.fillRect(0, 0, size.width, size.height);

    if (!notes.length && duration <= 0) {
      context.fillStyle = "rgba(226,232,240,0.8)";
      context.font = "600 18px Space Grotesk";
      context.fillText("No note data available yet", 24, size.height / 2);
    }
  }, [currentTime, duration, notes, sectionMarkers, size.height, size.width]);

  return (
    <div ref={containerRef} className={`relative overflow-hidden rounded-t-[28px] ${heightClassName}`}>
      <canvas ref={canvasRef} className="h-full w-full" />
    </div>
  );
}
