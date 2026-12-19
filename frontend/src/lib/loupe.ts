import type { Box } from "./api";

export interface Crop {
  /** Size and position of the page image behind a fixed window, in pixels. */
  width: number;
  height: number;
  x: number;
  y: number;
  /** The word's place inside the window. */
  word: { left: number; top: number; width: number; height: number };
}

/** Magnify the line around one word so that it fills a window of the given size. */
export function crop(box: Box, page: { width: number; height: number }, view: { width: number; height: number }): Crop {
  const word = { w: Math.max(1, (box[2] - box[0]) * page.width), h: Math.max(1, (box[3] - box[1]) * page.height) };
  // The word takes about half the window's height, and never more than 70% of its width.
  const scale = Math.min((view.height * 0.5) / word.h, (view.width * 0.7) / word.w);
  const width = page.width * scale;
  const height = page.height * scale;
  const clamp = (v: number, size: number, room: number) => (size <= room ? (room - size) / 2 : Math.min(0, Math.max(room - size, v)));
  const x = clamp(view.width / 2 - ((box[0] + box[2]) / 2) * width, width, view.width);
  const y = clamp(view.height / 2 - ((box[1] + box[3]) / 2) * height, height, view.height);
  return { width, height, x, y, word: { left: x + box[0] * width, top: y + box[1] * height, width: word.w * scale, height: word.h * scale } };
}
