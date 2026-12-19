import type { Box, ReadWord } from "./api";

/** Where a word is on the page. If its position is unknown, the gap between its neighbours on the same line. */
export function place(reading: readonly ReadWord[], index: number): { box: Box; exact: boolean } | null {
  const word = reading[index];
  if (!word) return null;
  if (word.b) return { box: word.b, exact: true };
  const seek = (step: 1 | -1) => {
    for (let i = index + step; reading[i] && reading[i]!.row === word.row; i += step) if (reading[i]!.b) return reading[i]!.b!;
    return null;
  };
  const before = seek(-1);
  const after = seek(1);
  const near = before ?? after;
  if (!near) return null;
  // With one neighbour, include it: two words read as one often share its box.
  if (!before) return { box: [Math.max(0, near[0] - 0.08), near[1], near[2], near[3]], exact: false };
  if (!after) return { box: [near[0], near[1], Math.min(1, near[2] + 0.12), near[3]], exact: false };
  const top = Math.min(before[1], after[1]);
  const bottom = Math.max(before[3], after[3]);
  if (after[0] - before[2] > 0.02) return { box: [before[2], top, after[0], bottom], exact: false };
  return { box: [before[0], top, after[2], bottom], exact: false };
}

/** The word under a point, or the closest one on that line. */
export function wordAt(reading: readonly ReadWord[], x: number, y: number): number | null {
  let best: number | null = null;
  let distance = 0.03;
  reading.forEach((word, i) => {
    if (!word.b) return;
    const [l, t, r, b] = word.b;
    const d = Math.hypot(Math.max(l - x, 0, x - r), Math.max(t - y, 0, y - b));
    if (d < distance) {
      distance = d;
      best = i;
    }
  });
  return best;
}
