import { useEffect, useMemo, useRef } from "react";
import type { Match } from "../lib/api";
import { segment, type Span } from "../lib/segments";

export interface Mark extends Span {
  look: "exact" | "near" | "meaning" | "phrase";
  number?: number;
  label: string;
}

export const matchMarks = (matches: Match[]): Mark[] => matches.map((m, i) => ({ id: `m${i}`, start: m.start, end: m.end, look: m.type, number: i + 1, label: `Similar passage ${i + 1}, ${m.source_title}` }));

/** The confirmed text with findings marked. A number in the text matches the number in the margin. */
export function MarkedText({ text, marks, current, onPick, label = "The student's text" }: { text: string; marks: Mark[]; current: string | null; onPick?: (id: string) => void; label?: string }) {
  const body = useRef<HTMLDivElement>(null);
  const paragraphs = useMemo(() => segment(text, marks), [text, marks]);
  const byId = useMemo(() => new Map(marks.map((m) => [m.id, m])), [marks]);

  useEffect(() => {
    if (!current) return;
    const el = body.current?.querySelector(`[data-ids~="${current}"]`);
    const r = el?.getBoundingClientRect();
    if (el && r && (r.top < 80 || r.bottom > innerHeight - 40) && matchMedia("(min-width: 64rem)").matches) el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth" });
  }, [current]);

  return (
    <section aria-label={label} className="sheet px-5 py-6 sm:px-8 sm:py-8">
      <div ref={body} className="max-w-[68ch] space-y-5 text-read break-words" data-inline>
        {paragraphs.map((line, i) => (
          <p key={i} className="whitespace-normal">
            {line.map((s, j) => {
              const top = s.ids[0] ? byId.get(s.ids[0]) : undefined;
              if (!top) return s.text;
              const opened = s.opens.map((id) => byId.get(id)!).filter((m) => m.number);
              return (
                <span key={j}>
                  {opened.map((m) => (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => onPick?.(m.id)}
                      aria-label={m.label}
                      aria-pressed={current === m.id}
                      className={`mr-1 inline-grid h-6 min-w-6 place-items-center rounded-full px-1 align-[0.1em] text-note leading-none font-semibold tabular-nums ${current === m.id ? "bg-teal text-white" : "border border-teal bg-sheet text-teal hover:bg-teal-wash"}`}
                    >
                      {m.number}
                    </button>
                  ))}
                  <mark data-ids={s.ids.join(" ")} className={`mark-${top.look} ${current && s.ids.includes(current) ? "mark-current" : ""}`}>
                    {s.text}
                  </mark>
                </span>
              );
            })}
          </p>
        ))}
      </div>
    </section>
  );
}
