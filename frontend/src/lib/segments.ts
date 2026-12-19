/** A stretch of the analysed text that a finding refers to. Offsets count characters as Python does. */
export interface Span {
  id: string;
  start: number;
  end: number;
}

export interface Segment {
  text: string;
  /** Findings that cover this stretch, shortest first, so the most specific one is on top. */
  ids: string[];
  /** True where a finding begins, for placing its number. */
  opens: string[];
}

/** Python counts an emoji as one character and JavaScript as two. */
export function toUtf16(text: string): (index: number) => number {
  if (!/[\ud800-\udbff]/.test(text)) return (i) => i;
  const at: number[] = [];
  let unit = 0;
  for (const char of text) {
    at.push(unit);
    unit += char.length;
  }
  at.push(unit);
  return (i) => at[Math.min(Math.max(i, 0), at.length - 1)]!;
}

/** Split text into paragraphs of segments, so that overlapping findings can be drawn. */
export function segment(text: string, spans: readonly Span[]): Segment[][] {
  const map = toUtf16(text);
  const all = spans.map((s) => ({ id: s.id, start: map(s.start), end: map(s.end) })).filter((s) => s.end > s.start);
  const out: Segment[][] = [];
  const seen = new Set<string>();
  for (const paragraph of text.matchAll(/[^\n](?:[^\n]|\n(?!\s*\n))*/g)) {
    const from = paragraph.index;
    const to = from + paragraph[0].length;
    const cuts = new Set([from, to]);
    for (const s of all) {
      if (s.start > from && s.start < to) cuts.add(s.start);
      if (s.end > from && s.end < to) cuts.add(s.end);
    }
    const edges = [...cuts].sort((a, b) => a - b);
    const line: Segment[] = [];
    for (let i = 0; i + 1 < edges.length; i++) {
      const [a, b] = [edges[i]!, edges[i + 1]!];
      const over = all.filter((s) => s.start < b && s.end > a).sort((x, y) => x.end - x.start - (y.end - y.start));
      const opens = over.map((s) => s.id).filter((id) => !seen.has(id));
      opens.forEach((id) => seen.add(id));
      line.push({ text: text.slice(a, b), ids: over.map((s) => s.id), opens });
    }
    if (line.some((s) => s.text.trim())) out.push(line);
  }
  return out;
}
