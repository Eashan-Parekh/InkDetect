import { useMemo, useState } from "react";
import { type Mark, MarkedText } from "../../components/MarkedText";
import { Notice } from "../../components/ui";
import type { Report, WritingItem } from "../../lib/api";
import { plural } from "../../lib/format";

export function WritingEvidence({ r }: { r: Report }) {
  const w = r.writing;
  const [phrase, setPhrase] = useState<string | null>(null);
  const marks = useMemo<Mark[]>(() => {
    const found = w.items.flatMap((i) => i.phrases ?? []).find((p) => p.phrase === phrase);
    return (found?.spans ?? []).map(([start, end], i) => ({ id: `p${i}`, start, end, look: "phrase", label: "" }));
  }, [w, phrase]);
  if (w.error) return <Notice title={w.error} />;
  return (
    <div>
      <p className="max-w-[68ch] text-lead">{r.said.writing}</p>
      <div className="mt-7 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,11fr)_minmax(0,10fr)]">
        <div className="sheet divide-y divide-rule lg:self-start">
          {w.items.map((item) => (
            <Item key={item.id} item={item} phrase={phrase} onPhrase={setPhrase} />
          ))}
          {w.hidden.length > 0 && (
            <section className="px-5 py-5 sm:px-7">
              <h2 className="font-semibold">Not measured</h2>
              <ul className="mt-1 space-y-1 text-graphite">
                {w.hidden.map((h) => (
                  <li key={h.name}>
                    {h.name}: {h.reason}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
        <div className="lg:sticky lg:top-4 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto" data-scrolls tabIndex={0} role="group" aria-label="Text of this assignment, scrollable">
          <MarkedText text={r.text} marks={marks} current={marks.length ? "p0" : null} />
        </div>
      </div>
    </div>
  );
}

function Item({ item, phrase, onPhrase }: { item: WritingItem; phrase: string | null; onPhrase: (p: string | null) => void }) {
  return (
    <section className="px-5 py-5 sm:px-7">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6">
        <h2 className="font-semibold">{item.name}</h2>
        <p className="font-semibold tabular-nums">{item.value}</p>
      </div>
      <p className="text-graphite">{item.detail}</p>
      {item.histogram && <Histogram bars={item.histogram} name={item.name} />}
      {item.phrases && item.phrases.length > 0 && (
        <ul className="mt-3 flex flex-wrap gap-2">
          {item.phrases.map((p) => (
            <li key={p.phrase}>
              <button
                type="button"
                aria-pressed={phrase === p.phrase}
                onClick={() => onPhrase(phrase === p.phrase ? null : p.phrase)}
                className={`min-h-9 rounded-control border px-3 text-left max-md:min-h-11 ${phrase === p.phrase ? "border-ink bg-ink text-white" : "border-edge hover:border-ink"}`}
              >
                {p.phrase}, {p.count} times
              </button>
            </li>
          ))}
        </ul>
      )}
      {item.sections && (
        <div className="mt-3 overflow-x-auto" data-scrolls tabIndex={0} role="group" aria-label="Table of parts">
          <table className="w-full min-w-80 text-left tabular-nums">
            <thead>
              <tr className="text-note text-graphite">
                <th className="py-1.5 pr-4 font-normal">Part</th>
                <th className="py-1.5 pr-4 text-right font-normal">Words</th>
                <th className="py-1.5 pr-4 text-right font-normal">Words per sentence</th>
                <th className="py-1.5 text-right font-normal">Letters per word</th>
              </tr>
            </thead>
            <tbody>
              {item.sections.map((s) => (
                <tr key={s.name} className="border-t border-rule">
                  <th scope="row" className="py-1.5 pr-4 font-normal">
                    {s.name}
                  </th>
                  <td className="py-1.5 pr-4 text-right">{s.words}</td>
                  <td className="py-1.5 pr-4 text-right">{s.sentence_length.toFixed(1)}</td>
                  <td className="py-1.5 text-right">{s.word_length.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-3 max-w-[62ch]">{item.explanation}</p>
      <p className="mt-1 max-w-[62ch] text-graphite">{item.innocent}</p>
    </section>
  );
}

function Histogram({ bars, name }: { bars: { label: string; count: number }[]; name: string }) {
  const most = Math.max(1, ...bars.map((b) => b.count));
  return (
    <div className="mt-4" role="img" aria-label={`${name}: ${bars.map((b) => `${b.label} words, ${plural(b.count, "sentence")}`).join("; ")}`}>
      <div aria-hidden className="flex h-24 items-end gap-1.5 max-sm:gap-1 border-b border-edge">
        {bars.map((b) => (
          <div key={b.label} className="flex h-full flex-1 flex-col items-center justify-end">
            <span className="text-note text-graphite tabular-nums">{b.count || ""}</span>
            <div className="w-full max-w-14 rounded-t-sheet bg-pen/75" style={{ height: `${(b.count / most) * 72}%` }} />
          </div>
        ))}
      </div>
      <div aria-hidden className="mt-1 flex gap-1.5 text-center max-sm:gap-1 text-note text-graphite tabular-nums">
        {bars.map((b) => (
          <span key={b.label} className="flex-1 whitespace-nowrap max-sm:text-[0.75rem]">
            {b.label}
          </span>
        ))}
      </div>
      <p aria-hidden className="mt-0.5 text-center text-note text-graphite">
        Words in a sentence
      </p>
    </div>
  );
}
