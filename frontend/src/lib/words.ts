import type { ReadWord } from "./api";

/** One word of the current text, and the word originally read at that place, if any. */
export interface TextWord {
  text: string;
  start: number;
  end: number;
  /** Index into the page's original reading. */
  read: number | null;
}

export interface Piece {
  gap: string;
  word: TextWord | null;
}

const norm = (s: string) => s.toLowerCase().replace(/[\u2018\u2019]/g, "'").replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");

/**
 * Match the current text to the original reading, so that highlights and image
 * positions survive editing. Unchanged stretches pair up first. Between them,
 * a run with the same number of words on both sides pairs one to one, which is
 * what happens when a word is corrected in place.
 */
export function matchWords(text: string, reading: readonly ReadWord[]): TextWord[] {
  const words: TextWord[] = [];
  for (const m of text.matchAll(/\S+/g)) words.push({ text: m[0], start: m.index, end: m.index + m[0].length, read: null });
  const a = words.map((w) => w.text);
  const b = reading.map((w) => w.t);

  let head = 0;
  while (head < a.length && head < b.length && a[head] === b[head]) words[head]!.read = head++;
  let tail = 0;
  while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) {
    words[a.length - 1 - tail]!.read = b.length - 1 - tail;
    tail++;
  }
  pair(words, b, head, a.length - tail, head, b.length - tail);
  return words;
}

function pair(words: TextWord[], b: string[], a0: number, a1: number, b0: number, b1: number) {
  const n = a1 - a0;
  const m = b1 - b0;
  if (!n || !m) return;
  if (n === m && n <= 3) {
    for (let k = 0; k < n; k++) words[a0 + k]!.read = b0 + k;
    return;
  }
  if (n * m > 4_000_000) return; // rewritten completely: nothing sensible to match
  // Longest common subsequence on normalised words.
  const x = words.slice(a0, a1).map((w) => norm(w.text) || w.text);
  const y = b.slice(b0, b1).map((w) => norm(w) || w);
  const width = m + 1;
  const table = new Uint16Array((n + 1) * width);
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      table[i * width + j] = x[i] === y[j] ? table[(i + 1) * width + j + 1]! + 1 : Math.max(table[(i + 1) * width + j]!, table[i * width + j + 1]!);
  let i = 0;
  let j = 0;
  let gapI = 0;
  let gapJ = 0;
  const close = (toI: number, toJ: number) => {
    if (toI - gapI === toJ - gapJ) for (let k = 0; k < toI - gapI; k++) words[a0 + gapI + k]!.read = b0 + gapJ + k;
  };
  while (i < n && j < m) {
    if (x[i] === y[j]) {
      close(i, j);
      words[a0 + i]!.read = b0 + j;
      gapI = ++i;
      gapJ = ++j;
    } else if (table[(i + 1) * width + j]! >= table[i * width + j + 1]!) i++;
    else j++;
  }
  close(n, m);
}

/** Split text into words and the whitespace before them, for display. */
export function pieces(text: string, words: readonly TextWord[]): Piece[] {
  const out: Piece[] = [];
  let at = 0;
  for (const word of words) {
    out.push({ gap: text.slice(at, word.start), word });
    at = word.end;
  }
  if (at < text.length) out.push({ gap: text.slice(at), word: null });
  return out;
}

export function replaceWord(text: string, word: TextWord, next: string): string {
  const clean = next.replace(/\s+/g, " ").trim();
  if (clean) return text.slice(0, word.start) + clean + text.slice(word.end);
  // Removing a word also removes one neighbouring space.
  const after = text[word.end] === " " ? word.end + 1 : word.end;
  const before = after === word.end && text[word.start - 1] === " " ? word.start - 1 : word.start;
  return text.slice(0, before) + text.slice(after);
}

/** A word still needs a look if the reader doubted it and it has been neither changed nor checked. */
export function needsCheck(word: TextWord, reading: readonly ReadWord[], checked: ReadonlySet<number>): boolean {
  if (word.read === null) return false;
  const original = reading[word.read];
  return !!original?.u && !checked.has(word.read) && original.t === word.text;
}
