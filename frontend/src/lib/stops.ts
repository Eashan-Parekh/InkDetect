import type { Page } from "./api";
import { matchWords, needsCheck, type TextWord } from "./words";

/** A place the teacher can step to: a word, or a spot where words may be missing. */
export interface Stop {
  page: number;
  /** Character offset in the page's text. For a missing stretch, where it would be inserted. */
  at: number;
  word: TextWord | null;
  missing: number | null;
  open: boolean;
}

export interface Draft {
  text: string;
  checked: ReadonlySet<number>;
}

/** Missing stretches share the list of checked words, numbered after the last word. */
export const missingId = (page: Pick<Page, "reading">, k: number) => (page.reading?.words.length ?? 0) + k;

/** Every marked word and every possible gap on one page, in reading order. */
export function stopsOn(page: Page, index: number, draft: Draft, words: readonly TextWord[] = matchWords(draft.text, page.reading?.words ?? [])): Stop[] {
  const reading = page.reading;
  if (!reading) return [];
  const out: Stop[] = [];
  for (const word of words) {
    const original = word.read === null ? null : reading.words[word.read];
    if (original?.u || original?.alt) out.push({ page: index, at: word.start, word, missing: null, open: needsCheck(word, reading.words, draft.checked) });
  }
  (reading.missing ?? []).forEach((gap, k) => {
    if (draft.checked.has(missingId(page, k))) return;
    const before = words.filter((w) => w.read !== null && w.read <= gap.after).pop();
    out.push({ page: index, at: before?.end ?? 0, word: null, missing: k, open: true });
  });
  return out.sort((a, b) => a.at - b.at || (a.missing === null ? 1 : -1));
}

/** The next open stop after a position, going round to the start once. */
export function nextOpen(stops: readonly Stop[], from: { page: number; at: number } | null, step: 1 | -1 = 1): Stop | null {
  const open = stops.filter((s) => s.open);
  if (!from) return (step === 1 ? open[0] : open[open.length - 1]) ?? null;
  const side = (s: Stop) => Math.sign(s.page - from.page || s.at - from.at);
  if (step === 1) return open.find((s) => side(s) > 0) ?? open[0] ?? null;
  return open.filter((s) => side(s) < 0).pop() ?? open[open.length - 1] ?? null;
}

/** Insert words at an offset, with single spaces around them. */
export function insertAt(text: string, at: number, words: string): string {
  const before = text.slice(0, at);
  const after = text.slice(at);
  return `${before}${before && !/\s$/.test(before) ? " " : ""}${words.trim()}${after && !/^\s/.test(after) ? " " : ""}${after}`;
}
