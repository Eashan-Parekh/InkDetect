import { Download } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "wouter";
import { DeleteAssignment, EditDetails, Originals, useAction } from "../components/AssignmentTools";
import { MarkedText, matchMarks } from "../components/MarkedText";
import { Button, buttonClass, ButtonLink, Notice, Skeleton, StateMark } from "../components/ui";
import { api, type Report } from "../lib/api";
import { when } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";
import { NotFound } from "./NotFound";
import { AIEvidence } from "./report/AIEvidence";
import { SimilarityEvidence } from "./report/SimilarityEvidence";
import { WritingEvidence } from "./report/WritingEvidence";

type Part = "report" | "ai" | "similarity" | "writing";
const PARTS: { id: Part; label: string; short?: string }[] = [
  { id: "report", label: "Report" },
  { id: "ai", label: "AI-writing indicators", short: "AI indicators" },
  { id: "similarity", label: "Similarity" },
  { id: "writing", label: "Writing" },
];

export function ReportScreen({ id, part }: { id: string; part: Part }) {
  const { data: r, error, refresh } = useData(() => api.report(id), id);
  const [, go] = useLocation();
  const again = useAction();
  useTitle(r ? `${PARTS.find((p) => p.id === part)!.label}, ${r.assignment.title}` : "");
  const busy = r && (r.assignment.status === "analysing" || r.assignment.status === "reading");
  useEffect(() => {
    if (busy) go(`/a/${id}`, { replace: true });
  }, [busy, go, id]);

  if (error?.status === 404) return <NotFound what="There is no report here." />;
  if (!r) return error ? <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} /> : <Skeleton lines={8} />;
  const a = r.assignment;
  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        <div className="min-w-0">
          <h1 className="text-title">{a.title}</h1>
          <p className="mt-1 text-graphite">{[a.student, `report made ${when(r.created_at).replace(/^(Today|Yesterday)/, (d) => d.toLowerCase())}`].filter(Boolean).join(", ")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ButtonLink href={`/a/${a.id}/text`}>Check the text</ButtonLink>
          <a href={api.reportPdf(a.id)} download className={buttonClass("primary")}>
            <Download size={18} aria-hidden />
            Download PDF
          </a>
        </div>
      </header>

      {r.stale && (
        <div className="mt-5">
          <Notice
            title="This report is out of date"
            action={
              <Button busy={again.busy && "Starting"} onClick={async () => (await again.run(() => api.analyse(a.id))) && go(`/a/${a.id}`)}>
                Update report
              </Button>
            }
          >
            The text or the assignment question has changed since it was made.
          </Notice>
        </div>
      )}
      {again.error && (
        <div className="mt-3">
          <Notice tone="error" title={again.error} />
        </div>
      )}

      <nav aria-label="Parts of this report" className="mt-6 flex overflow-x-auto border-b border-edge/60" data-scrolls>
        {PARTS.map((p) => (
          <Link
            key={p.id}
            href={`/a/${id}/${p.id}`}
            aria-current={p.id === part ? "page" : undefined}
            className={`-mb-px border-b-[3px] px-3 py-2.5 whitespace-nowrap transition-colors max-sm:px-2 sm:px-4 ${p.id === part ? "border-pen font-semibold text-ink" : "border-transparent text-graphite hover:text-ink"}`}
          >
            {p.short ? (
              <>
                <span className="sm:hidden">{p.short}</span>
                <span className="max-sm:hidden">{p.label}</span>
              </>
            ) : (
              p.label
            )}
          </Link>
        ))}
      </nav>

      <div className="mt-7">
        {part === "report" && <Overview r={r} />}
        {part === "ai" && <AIEvidence r={r} />}
        {part === "similarity" && <SimilarityEvidence r={r} />}
        {part === "writing" && <WritingEvidence r={r} />}
      </div>

      <footer className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-edge/50 pt-5">
        <div className="min-w-0 flex-1 basis-72">
          <Originals a={a} onChange={refresh} />
        </div>
        <div className="flex flex-wrap gap-2">
          <EditDetails a={a} onSaved={refresh} />
          <DeleteAssignment a={a} small />
        </div>
      </footer>
    </>
  );
}

/** Findings in the margin, in a fixed order, and the page they refer to beside them. */
function Overview({ r }: { r: Report }) {
  const [current, setCurrent] = useState<string | null>(null);
  const live = useMemo(() => r.similarity.matches.filter((m) => !m.discounted), [r]);
  const marks = useMemo(() => matchMarks(live), [live]);
  const a = `/a/${r.assignment.id}`;
  return (
    <>
    <p className="max-w-[62ch] text-lead">{r.said.overall}</p>
    <p className="mt-1 max-w-[72ch] text-graphite">{r.said.review}</p>
    <div className="mt-8 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,10fr)_minmax(0,11fr)]">
      <div className="divide-y divide-edge/50">
        <Finding title="Transcription" first>
          <p>{r.said.transcription}</p>
          {r.transcription.method === "ocr" && (
            <More href={`${a}/text`}>{r.transcription.unchecked || r.transcription.gaps ? "Check the remaining words" : "Compare the text with the page"}</More>
          )}
        </Finding>
        <Finding title="AI-writing indicators">
          <AIResult r={r} />
          <More href={`${a}/ai`}>{r.ai.state === "INSUFFICIENT_EVIDENCE" ? "Why this was not assessed" : "How this was measured"}</More>
        </Finding>
        <Finding title="Similarity">
          <p>{r.said.similarity}</p>
          <p className="mt-1 text-graphite">{r.said.searched}</p>
          {live.length > 0 && (
            <ol className="mt-3 space-y-1">
              {live.slice(0, 5).map((m, i) => (
                <li key={i}>
                  <button
                    type="button"
                    aria-pressed={current === `m${i}`}
                    onClick={() => setCurrent(current === `m${i}` ? null : `m${i}`)}
                    className={`flex w-full items-baseline gap-2.5 rounded-control px-2 py-2 text-left transition-colors hover:bg-teal-wash ${current === `m${i}` ? "bg-teal-wash" : ""}`}
                  >
                    <span className={`grid size-6 shrink-0 place-items-center rounded-full text-note font-semibold tabular-nums ${current === `m${i}` ? "bg-teal text-white" : "border border-teal bg-sheet text-teal"}`}>{i + 1}</span>
                    <span className="min-w-0">
                      <span className="font-semibold">{m.source_title}</span>
                      <span className="block text-graphite">
                        {KIND[m.type]}, {m.words} words
                      </span>
                    </span>
                  </button>
                </li>
              ))}
            </ol>
          )}
          {live.length > 0 && <More href={`${a}/similarity`}>{live.length > 5 ? `Compare all ${live.length} passages side by side` : "Compare side by side"}</More>}
        </Finding>
        <Finding title="Writing">
          <p>{r.said.writing}</p>
          {!r.writing.error && <More href={`${a}/writing`}>See the measurements</More>}
        </Finding>
        <Finding title="Limitations">
          <ul className="list-disc space-y-1.5 pl-5 marker:text-edge">
            {r.said.limitations.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ul>
        </Finding>
        <Finding title="Fair next steps">
          <ol className="list-decimal space-y-1.5 pl-5 marker:text-graphite">
            {r.said.next_steps.map((x) => (
              <li key={x}>{x}</li>
            ))}
          </ol>
        </Finding>
      </div>
      <div className="lg:sticky lg:top-4 lg:max-h-[calc(100dvh-2rem)] lg:self-start lg:overflow-y-auto" data-scrolls tabIndex={0} role="group" aria-label="Text of this assignment, scrollable">
        <MarkedText text={r.text} marks={marks} current={current} onPick={(id) => setCurrent(current === id ? null : id)} />
      </div>
    </div>
    </>
  );
}

export const KIND = { exact: "Same wording", near: "Nearly the same wording", meaning: "Similar meaning" } as const;

function Finding({ title, first, children }: { title: string; first?: boolean; children: ReactNode }) {
  return (
    <section className={`${first ? "pb-6" : "py-6"} max-w-[62ch]`}>
      <h2 className="mb-2 text-head">{title}</h2>
      {children}
    </section>
  );
}

function More({ href, children }: { href: string; children: ReactNode }) {
  return (
    <p className="mt-3">
      <Link href={href} className="link">
        {children}
      </Link>
    </p>
  );
}

/** One of four outcomes. "Not assessed" looks unlike the others, so that it cannot be taken for a finding. */
export function AIResult({ r }: { r: Report }) {
  const { state, label, headline, reasons } = r.ai;
  if (state === "INSUFFICIENT_EVIDENCE")
    return (
      <div className="rounded-control border-2 border-dashed border-edge px-4 py-4">
        <p className="flex items-center gap-2.5 font-semibold text-graphite">
          <StateMark state={state} />
          {label}
        </p>
        <p className="mt-2 text-lead">{headline}</p>
        {reasons.map((x) => (
          <p key={x.code} className="mt-1.5">
            {x.text}
          </p>
        ))}
        <p className="mt-1.5 text-graphite">This says nothing about who wrote the work.</p>
      </div>
    );
  return (
    <div className="flex gap-3.5">
      <span className="pt-0.5">
        <StateMark state={state} size={26} />
      </span>
      <div>
        <p className="font-semibold">{label}</p>
        <p className="mt-1 text-lead">{headline}</p>
        {r.said.ai_notes.map((x) => (
          <p key={x} className="mt-2 max-w-[65ch] text-graphite">
            {x}
          </p>
        ))}
      </div>
    </div>
  );
}
