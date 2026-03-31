export interface PianoKey {
  midi: number;
  isBlack: boolean;
  left: number;
  width: number;
  whiteIndex: number;
}

const BLACK_PITCH_CLASSES = new Set([1, 3, 6, 8, 10]);

export function isBlackKey(midi: number): boolean {
  return BLACK_PITCH_CLASSES.has(midi % 12);
}

export function buildPianoLayout(minPitch = 21, maxPitch = 108): PianoKey[] {
  const whiteIndexes = new Map<number, number>();
  let whiteCount = 0;

  for (let midi = minPitch; midi <= maxPitch; midi += 1) {
    if (!isBlackKey(midi)) {
      whiteIndexes.set(midi, whiteCount);
      whiteCount += 1;
    }
  }

  const keys: PianoKey[] = [];
  for (let midi = minPitch; midi <= maxPitch; midi += 1) {
    const black = isBlackKey(midi);
    if (!black) {
      const whiteIndex = whiteIndexes.get(midi) ?? 0;
      keys.push({
        midi,
        isBlack: false,
        left: whiteIndex / whiteCount,
        width: 1 / whiteCount,
        whiteIndex,
      });
      continue;
    }

    let previousWhite = midi - 1;
    while (previousWhite >= minPitch && isBlackKey(previousWhite)) {
      previousWhite -= 1;
    }
    const previousWhiteIndex = whiteIndexes.get(previousWhite) ?? 0;
    keys.push({
      midi,
      isBlack: true,
      left: (previousWhiteIndex + 0.64) / whiteCount,
      width: 0.62 / whiteCount,
      whiteIndex: previousWhiteIndex,
    });
  }

  return keys;
}

export function getPitchFrame(layout: PianoKey[], pitch: number, width: number): { x: number; width: number } {
  const key = layout.find((item) => item.midi === pitch) ?? layout[0];
  return {
    x: key.left * width,
    width: key.width * width,
  };
}
