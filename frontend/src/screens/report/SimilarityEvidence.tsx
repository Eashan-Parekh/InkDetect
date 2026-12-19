import { useMemo, useState } from "react";
import { MarkedText, matchMarks } from "../../components/MarkedText";
import { ButtonLink, Notice } from "../../components/ui";
import type { Match, Report } from "../../lib/api";
import { plural } from "../../lib/format";
import { KIND } from "../Report";

const EXPLAIN: Record<Match["type"], string> = {
  exact: "The same words in the same order.",
  near: "The same passage with some words changed, added or left out.",
  meaning: "Several sentences that say similar things in the same order. This is weaker evidence, because essays on one question often do.",
};

export function SimilarityEvidence({ r }: { r: Report }) {
  const s = r.similarity;
  const live = useMemo(() => s.matches.filter((m) => !m.discounted), [s]);
  const set = useMemo(() => s.matches.filter((m) => m.discounted), [s]);
  const marks = useMemo(() => matchMarks(live), [live]);
  const [current, setCurrent] = useState<string | null>(live.length ? "m0" : null);
  const searched = s.searched.reference + s.searched.assignment;
  if (s.error) return <Notice title={s.error} />;
  return (
    <div>
      <div className="max-w-[68ch]">
        <p className="text-lead">{r.said.similarity}</p>
        <p className="mt-1 text-graphite">{r.said.searched}</p>
        {s.note && <p className="mt-1 text-graphite">{s.note}</p>}
        {!!s.removed_sources && <p className="mt-1 text-graphite">{plural(s.removed_sources, "source has", "sources have")} since been deleted, and the matches with {s.removed_sources === 1 ? "it" : "them"} were removed.</p>}
      </div>
      {!searched && (
        <div className="mt-5">
          <ButtonLink href="/references">Add a reference to compare with</ButtonLink>
        </div>
      )}
      <div className="mt-7 grid gap-x-10 gap-y-8 lg:grid-cols-[minmax(0,11fr)_minmax(0,10fr)]">
        <div className="lg:self-start">
          <MarkedText text={r.text} marks={marks} current={current} onPick={setCurrent} />
        </div>
        <div className="space-y-4 lg:sticky lg:top-4 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto lg:p-1" data-scrolls={live.length ? true : undefined}>
          {live.length > 0 && <h2 className="text-head">Passages side by side</h2>}
          <ol className="space-y-3">
            {live.map((m, i) => (
              <Passage key={i} m={m} n={i + 1} open={current === `m${i}`} onOpen={() => setCurrent(current === `m${i}` ? null : `m${i}`)} />
            ))}
          </ol>
          {set.length > 0 && (
            <details className="text-note">
              <summary className="min-h-8 rounded-control py-1 max-md:min-h-11 max-md:py-2.5 font-semibold text-pen marker:text-pen">{plural(set.length, "passage")} not counted</summary>
              <ul className="mt-1 space-y-3">
                {set.map((m, i) => (
                  <li key={i}>
                    <q className="break-words">{m.excerpt}</q>
                    <span className="block text-graphite">
                      {m.discounted} Also in {m.source_title}.
                    </span>
                  </li>
                ))}
              </ul>
            </details>
          )}
          <section className="text-note text-graphite">
            <h2 className="font-semibold text-ink">What the lines mean</h2>
            <ul className="mt-1 space-y-1">
              {(Object.keys(EXPLAIN) as Match["type"][]).map((k) => (
                <li key={k}>
                  <span className={`mark-${k} text-ink`}>{KIND[k]}</span>: {EXPLAIN[k]}
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </div>
  );
}

function Passage({ m, n, open, onOpen }: { m: Match; n: number; open: boolean; onOpen: () => void }) {
  return (
    <li className={`rounded-control border bg-sheet ${open ? "border-teal" : "border-rule"}`}>
      <h3>
        <button type="button" aria-expanded={open} onClick={onOpen} className="flex w-full items-baseline gap-3 rounded-control px-4 py-3 text-left hover:bg-teal-wash">
          <span className={`grid size-6 shrink-0 place-items-center rounded-full text-note font-semibold tabular-nums ${open ? "bg-teal text-white" : "border border-teal text-teal"}`}>{n}</span>
          <span className="min-w-0">
            <span className="font-semibold break-words">{m.source_title}</span>
            <span className="block font-normal text-graphite">
              {KIND[m.type]}, {m.words} words, from {m.source_kind === "reference" ? "a reference" : "another assignment"}
            </span>
          </span>
        </button>
      </h3>
      {open && (
        <div className="grid gap-4 border-t border-rule px-4 py-4 sm:grid-cols-2">
          <Side label="This work" text={m.excerpt} look={m.type} />
          <Side label="Source" text={m.source_excerpt} look={m.type} />
        </div>
      )}
    </li>
  );
}

function Side({ label, text, look }: { label: string; text: string; look: Match["type"] }) {
  return (
    <section aria-label={label}>
      <p className="mb-1 text-note font-semibold text-graphite">{label}</p>
      <blockquote className="leading-7 break-words">
        <span className={`mark-${look}`}>{text}</span>
      </blockquote>
    </section>
  );
}
