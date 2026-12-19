import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { type KeyboardEvent, type MouseEvent, memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation } from "wouter";
import { DeleteAssignment, EditDetails, Originals, useAction } from "../components/AssignmentTools";
import { Loupe, type LoupeWord } from "../components/Loupe";
import { PageImage } from "../components/PageImage";
import { Button, Dialog, Notice, Skeleton } from "../components/ui";
import { type AssignmentDetail, api, type Box, type Page } from "../lib/api";
import { isBusy } from "../lib/assignments";
import { plural } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";
import { place } from "../lib/place";
import { type Draft, insertAt, missingId, nextOpen, type Stop, stopsOn } from "../lib/stops";
import { useTranscript } from "../lib/transcript";
import { matchWords, needsCheck, pieces, replaceWord, type TextWord } from "../lib/words";
import { NotFound } from "./NotFound";

const oneReader = (p: Page) => p.method === "ocr" && p.reading?.quality.readers === "one reader";
const SINGLE: Record<string, string> = {
  second_reader_missing: "The second one is not installed. Settings lists what is missing.",
  second_reader_failed: "The second one stopped before it finished.",
  second_reader_empty: "The second one found no words.",
};

export function TextCheck({ id }: { id: string }) {
  const { data, error, refresh } = useData(() => api.assignment(id), id);
  const [, go] = useLocation();
  useTitle(data ? `Check the text, ${data.title}` : "");
  const elsewhere = data && (isBusy(data) || data.status === "failed");
  useEffect(() => {
    if (elsewhere) go(`/a/${id}`, { replace: true });
  }, [elsewhere, go, id]);

  if (error?.status === 404) return <NotFound what="This assignment is not here." />;
  if (!data) return error ? <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} /> : <Skeleton lines={8} />;
  if (elsewhere) return <Skeleton lines={8} />;
  return <Editor key={`${data.transcript_version}-${data.page_list.map((p) => p.id).join()}`} a={data} reload={refresh} />;
}

interface Selected {
  page: number;
  at: number;
  missing: number | null;
}

function Editor({ a, reload }: { a: AssignmentDetail; reload: () => void }) {
  const t = useTranscript(a);
  const [, go] = useLocation();
  const [selected, setSelected] = useState<Selected | null>(null);
  const [page, setPage] = useState(0);
  const [asking, setAsking] = useState(false);
  const [pane, setPane] = useState<"text" | "page">("text");
  const confirm = useAction();
  const change = useAction();
  const opener = useRef<HTMLElement | null>(null);

  const words = useMemo(() => a.page_list.map((p, i) => matchWords(t.drafts[i]!.text, p.reading?.words ?? [])), [a, t.drafts]);
  const stops = useMemo(() => a.page_list.flatMap((p, i) => stopsOn(p, i, t.drafts[i]!, words[i]!)), [a, t.drafts, words]);
  const left = stops.filter((s) => s.open).length;
  const single = a.page_list.filter(oneReader).length;
  const unread = a.page_list.filter((p) => p.method === "pending" && !p.text).length;
  const failed = a.page_list.filter((p, i) => p.method === "failed" && !t.drafts[i]!.text.trim()).length;

  const select = useCallback((s: Stop | null) => {
    setSelected(s && { page: s.page, at: s.at, missing: s.missing });
    if (s) setPage(s.page);
  }, []);
  const selectWord = useCallback((index: number, word: TextWord) => {
    setSelected({ page: index, at: word.start, missing: null });
    setPage(index);
  }, []);

  const current = selected && selected.missing === null ? (words[selected.page]!.find((w) => w.start === selected.at) ?? null) : null;

  // Keep the selected word in view, below the sticky panel.
  useEffect(() => {
    if (!selected) return;
    const frame = requestAnimationFrame(() => {
      const mark = document.querySelector<HTMLElement>(".mark-selected");
      const panel = document.getElementById("loupe");
      if (!mark || !panel) return;
      const m = mark.getBoundingClientRect();
      const top = panel.getBoundingClientRect().height + 24;
      if (m.top < top || m.bottom > innerHeight - 48) window.scrollBy({ top: m.top - top - (innerHeight - top) * 0.3, behavior: "instant" });
    });
    return () => cancelAnimationFrame(frame);
  }, [selected]);

  const close = () => {
    setSelected(null);
    opener.current?.focus();
  };
  /** Save a decision about the selected place, then go to the next open one. */
  const decide = (draft: Partial<Draft>, resume: number) => {
    const s = selected!;
    const index = s.page;
    const next = { ...t.drafts[index]!, ...draft };
    t.change(index, draft);
    const after = a.page_list.flatMap((p, i) => stopsOn(p, i, i === index ? next : t.drafts[i]!));
    select(nextOpen(after, { page: index, at: resume }));
  };
  const commit = (value: string) => {
    if (!selected || !current) return;
    const draft = t.drafts[selected.page]!;
    const checked = current.read === null ? draft.checked : new Set([...draft.checked, current.read]);
    const text = value.trim() === current.text ? draft.text : replaceWord(draft.text, current, value);
    decide({ ...(text === draft.text ? {} : { text }), ...(checked.size === draft.checked.size ? {} : { checked }) }, current.start + Math.max(0, value.trim().length - 1));
  };
  const settleGap = (add: string | null) => {
    if (!selected || selected.missing === null) return;
    const draft = t.drafts[selected.page]!;
    const checked = new Set([...draft.checked, missingId(a.page_list[selected.page]!, selected.missing)]);
    decide({ checked, ...(add ? { text: insertAt(draft.text, selected.at, add) } : {}) }, selected.at + (add?.length ?? 0));
  };
  const step = (direction: 1 | -1) => {
    const from = selected;
    const side = stops.filter((s) => (from ? (Math.sign(s.page - from.page || s.at - from.at) || (s.missing === from.missing ? 0 : s.missing === null ? 1 : -1)) === direction : true));
    const next = direction === 1 ? side[0] : side[side.length - 1];
    if (next) select(next);
  };
  const begin = (direction: 1 | -1) => {
    opener.current = document.activeElement as HTMLElement;
    setPane("text");
    select(nextOpen(stops, selected, direction));
  };

  const finish = async () => {
    setAsking(false);
    await confirm.run(async () => {
      if (!(await t.flush())) return;
      await api.confirm(a.id, t.version());
      go(`/a/${a.id}`);
    });
  };
  /** Page changes happen on the server, so everything typed is saved first. */
  const restructure = (work: () => Promise<unknown>) =>
    change.run(async () => {
      if (!(await t.flush())) return;
      await work();
      reload();
    });

  const info = selected ? describe(a, selected, current) : null;
  const marks = useMemo(() => {
    const reading = a.page_list[page]?.reading;
    if (!reading) return [];
    return stops.filter((s) => s.open && s.page === page).map((s) => (s.missing !== null ? reading.missing![s.missing]!.b : s.word!.read !== null ? reading.words[s.word!.read]!.b : null)).filter((b): b is Box => !!b);
  }, [a, stops, page]);
  const readWord = (read: number) => {
    const word = words[page]!.find((w) => w.read === read);
    if (word) (setPane("text"), selectWord(page, word));
  };
  const problem = confirm.error ?? change.error;

  return (
    <>
      <header className="flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        <div className="min-w-0">
          <h1 className="text-title">{a.title}</h1>
          <p className="mt-1 text-graphite">{[a.student, plural(a.pages, "page")].filter(Boolean).join(", ")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {a.report && (
            <Link href={`/a/${a.id}/report`} className="link px-2">
              Open the report
            </Link>
          )}
          <Button look="primary" busy={confirm.busy && "Saving"} onClick={() => (left || unread || failed ? setAsking(true) : void finish())}>
            {a.report ? "Confirm text and update report" : "Confirm text"}
          </Button>
        </div>
      </header>

      <div className="mt-5 space-y-3">
        {t.error && (
          <Notice
            tone="error"
            title={t.error.message}
            action={t.error.status === 409 || t.error.status === 404 ? <Button onClick={() => location.reload()}>Reload</Button> : <Button onClick={() => void t.flush()}>Try again</Button>}
          >
            {t.error.status !== 409 && t.error.status !== 404 && "Your changes are still here and have not been lost."}
          </Notice>
        )}
        {problem && <Notice tone="error" title={problem} />}
        {single > 0 && (
          <Notice title={single === a.page_list.length ? "This text was read by only one of the two readers" : `${plural(single, "page was", "pages were")} read by only one of the two readers`}>
            {SINGLE[a.page_list.find(oneReader)?.reading?.quality.note ?? ""]} In testing, one reader alone made about twice as many mistakes, so more words are highlighted.
          </Notice>
        )}
        {unread > 0 && (
          <Notice title={`${plural(unread, "page has", "pages have")} not been read yet`} action={<Button busy={change.busy && "Starting"} onClick={() => void restructure(() => api.retry(a.id))}>Read remaining pages</Button>}>
            Reading was stopped before the end.
          </Notice>
        )}
      </div>

      <div className="mt-5 flex gap-1 lg:hidden" role="group" aria-label="Show">
        {(["text", "page"] as const).map((p) => (
          <button key={p} type="button" aria-pressed={pane === p} onClick={() => setPane(p)} className={`min-h-11 flex-1 rounded-control font-semibold ${pane === p ? "bg-ink text-white" : "border border-edge bg-sheet"}`}>
            {p === "text" ? "Text" : "Page image"}
          </button>
        ))}
      </div>

      <div className="mt-5 grid gap-x-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] xl:grid-cols-[minmax(0,11fr)_minmax(0,12fr)]">
        <div className={`${pane === "page" ? "" : "max-lg:hidden"} h-[calc(100dvh-9rem)] lg:sticky lg:top-4 lg:h-[calc(100dvh-2rem)]`}>
          <PageImage
            assignment={a.id}
            pages={a.page_list}
            current={page}
            onPage={(i) => {
              setPage(i);
              setSelected(null);
              document.getElementById(`page-${i}`)?.scrollIntoView({ block: "start" });
            }}
            marks={marks}
            selected={info?.spot && selected?.page === page ? info.spot : null}
            onWord={readWord}
            deleted={!!a.originals_deleted_at}
          />
        </div>

        <div className={pane === "text" ? "min-w-0" : "min-w-0 max-lg:hidden"}>
          <div id="loupe" className="sticky top-0 z-10 -mx-1 bg-desk px-1 pt-2 pb-3 lg:top-2 lg:pt-0">
            {info ? (
              <Loupe word={info.word} count={left === 1 ? "1 left" : `${left} left`} onCommit={commit} onAdd={settleGap} onDismiss={() => settleGap(null)} onStep={step} onClose={close} />
            ) : (
              <div className="flex min-h-11 flex-wrap items-center justify-between gap-3">
                <p>
                  <strong className="font-semibold">{left ? `${plural(left, "place")} left to check` : "Nothing left to check"}</strong>
                  {!left && a.page_list.some((p) => p.method === "ocr") && <span className="block text-note text-graphite">In testing, about 1 handwritten word in 18 was left out without a mark. Compare each line with the page once.</span>}
                </p>
                <Button disabled={!left} onClick={() => begin(1)}>
                  Next word to check
                </Button>
              </div>
            )}
          </div>
          <p className="sr-only" role="status">
            <span data-testid="words-left">{plural(left, "place")} left to check</span>
          </p>

          <section aria-label="Text" className="sheet">
            {a.page_list.map((p, i) => (
              <PageText
                key={p.id}
                a={a}
                page={p}
                index={i}
                draft={t.drafts[i]!}
                words={words[i]!}
                stops={stops}
                selected={selected?.page === i ? selected : null}
                busy={change.busy}
                onSelect={selectWord}
                onStop={select}
                onOpen={(el) => (opener.current = el)}
                onSave={(text) => (setSelected(null), t.change(i, { text }))}
                onMove={(to) => void restructure(() => api.reorder(a.id, moved(a.page_list.map((x) => x.id), i, to)))}
                onRemove={() => restructure(() => api.removePage(a.id, p.id))}
                onRetry={() => void restructure(() => api.retry(a.id))}
              />
            ))}
          </section>
          <p className="mt-2 min-h-5 text-note text-graphite" aria-live="polite">
            {t.saving === "saving" ? "Saving" : t.saving === "saved" ? "All changes are saved on this Mac." : "Not saved yet"}
          </p>
          <Legend />
          <footer className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-3 border-t border-rule pt-5">
            <div className="min-w-0 flex-1 basis-72">
              <Originals a={a} onChange={reload} />
            </div>
            <div className="flex flex-wrap gap-2">
              <EditDetails a={a} onSaved={() => void t.flush().then(reload)} />
              <DeleteAssignment a={a} small />
            </div>
          </footer>
        </div>
      </div>

      <Dialog
        open={asking}
        title="Confirm the text as it is?"
        onClose={() => setAsking(false)}
        actions={
          <>
            <Button onClick={() => setAsking(false)}>Keep checking</Button>
            <Button look="primary" onClick={() => void finish()}>
              Confirm anyway
            </Button>
          </>
        }
      >
        {left > 0 && <p>{left === 1 ? "1 word is still highlighted" : `${left.toLocaleString("en-US")} words are still highlighted`} because the reading was doubtful. Wrong words make every part of the report less reliable. If too many may be wrong, AI-writing indicators will not be assessed.</p>}
        {failed + unread > 0 && <p>{plural(failed + unread, "page")} could not be read and will be missing from the report.</p>}
      </Dialog>
    </>
  );
}

function moved<T>(list: T[], from: number, to: number): T[] {
  const out = [...list];
  out.splice(to, 0, ...out.splice(from, 1));
  return out;
}

/** What the loupe should show for the selected place. */
function describe(a: AssignmentDetail, s: Selected, current: TextWord | null): { word: LoupeWord; spot: { box: Box; exact: boolean } | null } | null {
  const page = a.page_list[s.page]!;
  const reading = page.reading;
  const gap = s.missing !== null ? reading?.missing?.[s.missing] : null;
  if (!current && !gap) return null;
  const original = current?.read != null ? reading?.words[current.read] : undefined;
  const spot = gap ? { box: gap.b, exact: true } : current?.read != null && reading ? place(reading.words, current.read) : null;
  const size = page.width && page.height ? { width: page.width, height: page.height } : null;
  return {
    spot,
    word: {
      key: `${s.page}-${s.at}-${s.missing}`,
      text: current?.text ?? "",
      original: original && original.t !== current!.text ? original.t : null,
      alt: original?.alt ?? null,
      doubtful: !!original?.u,
      gap: gap?.t ?? null,
      strip: spot && size && page.has_image ? { src: api.image(a.id, page.id), size, ...spot } : null,
      noStrip: a.originals_deleted_at ? "The original image has been deleted, so this word cannot be compared with the page." : "The place of this word on the page is not known. Look for it in the page image.",
    },
  };
}

interface PageTextProps {
  a: AssignmentDetail;
  page: Page;
  index: number;
  draft: Draft;
  words: TextWord[];
  stops: Stop[];
  selected: Selected | null;
  busy: boolean;
  onSelect: (index: number, word: TextWord) => void;
  onStop: (s: Stop) => void;
  onOpen: (el: HTMLElement) => void;
  onSave: (text: string) => void;
  onMove: (to: number) => void;
  onRemove: () => Promise<boolean>;
  onRetry: () => void;
}

function PageText(p: PageTextProps) {
  const { page, index, draft } = p;
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const editButton = useRef<HTMLButtonElement>(null);
  const many = p.a.page_list.length > 1;
  const n = index + 1;
  const empty = !draft.text.trim();
  const leave = () => {
    setEditing(false);
    requestAnimationFrame(() => editButton.current?.focus());
  };
  const tool = "grid size-10 place-items-center rounded-control text-graphite hover:bg-desk hover:text-ink disabled:text-rule disabled:hover:bg-transparent max-md:size-11";

  return (
    <div id={`page-${index}`} className="scroll-mt-24 border-rule px-5 py-5 not-first:border-t sm:px-8 sm:py-7">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h2 className="font-semibold text-graphite">Page {n}</h2>
        <div className="flex items-center">
          {!editing && page.method !== "pending" && !(page.method === "failed" && empty) && (
            <Button ref={editButton} look="quiet" small onClick={() => setEditing(true)} aria-label={`Edit text of page ${n}`}>
              Edit text
            </Button>
          )}
          {many && (
            <>
              <button type="button" className={tool} disabled={p.busy || index === 0} aria-label={`Move page ${n} up`} title="Move up" onClick={() => p.onMove(index - 1)}>
                <ArrowUp size={18} aria-hidden />
              </button>
              <button type="button" className={tool} disabled={p.busy || index === p.a.page_list.length - 1} aria-label={`Move page ${n} down`} title="Move down" onClick={() => p.onMove(index + 1)}>
                <ArrowDown size={18} aria-hidden />
              </button>
              <button type="button" className={tool} disabled={p.busy} aria-label={`Remove page ${n}`} title="Remove page" onClick={() => setRemoving(true)}>
                <Trash2 size={17} aria-hidden />
              </button>
            </>
          )}
        </div>
      </div>

      {editing ? (
        <PlainText label={`Text of page ${n}`} text={draft.text} onCancel={leave} onSave={(text) => (p.onSave(text), leave())} />
      ) : page.method === "pending" ? (
        <p className="py-4 text-graphite">This page has not been read yet.</p>
      ) : page.method === "failed" && empty ? (
        <div className="space-y-4">
          <Notice tone="error" title={`Page ${n} could not be read`} action={p.a.originals_deleted_at ? undefined : <Button onClick={p.onRetry}>Try reading again</Button>}>
            {page.error} You can also type the text yourself.
          </Notice>
          <PlainText label={`Text of page ${n}`} text="" onSave={p.onSave} />
        </div>
      ) : empty ? (
        <p className="py-4 text-graphite">No text was found on this page.</p>
      ) : (
        <Words {...p} />
      )}

      <Dialog
        open={removing}
        title={`Remove page ${n}?`}
        onClose={() => setRemoving(false)}
        actions={
          <>
            <Button onClick={() => setRemoving(false)}>Cancel</Button>
            <Button look="danger" onClick={() => (setRemoving(false), void p.onRemove())}>
              Remove page
            </Button>
          </>
        }
      >
        <p>Its image and text will be deleted from this Mac. This cannot be undone.</p>
      </Dialog>
    </div>
  );
}

function PlainText({ label, text, onSave, onCancel }: { label: string; text: string; onSave: (text: string) => void; onCancel?: () => void }) {
  const [value, setValue] = useState(text);
  return (
    <div>
      <textarea
        aria-label={label}
        value={value}
        autoFocus={!!onCancel}
        onChange={(e) => setValue(e.target.value)}
        rows={Math.min(24, Math.max(6, Math.ceil(text.length / 60) + (text.match(/\n/g)?.length ?? 0)))}
        spellCheck={false}
        className="block w-full rounded-control border border-edge px-3 py-2.5 text-read focus-visible:outline-offset-0"
      />
      <p className="mt-2 text-note text-graphite">Keep the student's own spelling and grammar. Leave an empty line between paragraphs.</p>
      <div className="mt-3 flex gap-3">
        <Button look="primary" disabled={value === text} onClick={() => onSave(value)}>
          Save text
        </Button>
        {onCancel && <Button onClick={onCancel}>Cancel</Button>}
      </div>
    </div>
  );
}

/** Words as text. Only the marked ones are buttons, so a screen reader hears sentences and not hundreds of controls. */
const Words = memo(function Words({ page, index, draft, words, stops, selected, onSelect, onStop, onOpen }: PageTextProps) {
  const reading = page.reading;
  const gaps = stops.filter((s) => s.page === index && s.missing !== null);
  const marked = stops.filter((s) => s.page === index && s.word);
  const entry = (selected?.missing === null ? marked.find((s) => s.at === selected.at) : undefined) ?? marked.find((s) => s.open) ?? marked[0];
  const click = (e: MouseEvent<HTMLDivElement>) => {
    const el = (e.target as HTMLElement).closest<HTMLElement>("[data-word]");
    const word = el && words[Number(el.dataset.word)];
    if (!el || !word || getSelection()?.toString()) return;
    onOpen(el.tagName === "BUTTON" ? el : (document.activeElement as HTMLElement));
    onSelect(index, word);
  };
  const arrows = (e: KeyboardEvent<HTMLDivElement>) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const all = [...e.currentTarget.querySelectorAll<HTMLButtonElement>("button[data-word]")];
    const to = all[all.indexOf(e.target as HTMLButtonElement) + (e.key === "ArrowRight" ? 1 : -1)];
    if (to) (e.preventDefault(), to.focus());
  };
  const gapsAt = (offset: number) =>
    gaps.filter((g) => g.at === offset).map((g) => (
      <button
        key={`gap-${g.missing}`}
        type="button"
        onClick={(e) => (onOpen(e.currentTarget), onStop(g))}
        className={`mx-1.5 inline-flex min-h-6 items-center gap-1 rounded-control border border-dashed border-edge bg-highlighter-soft px-1.5 align-baseline text-note ${selected?.missing === g.missing ? "mark-selected" : ""}`}
      >
        <Plus size={13} aria-hidden />
        Words missing here?
      </button>
    ));
  if (!reading)
    return (
      <div data-inline className="max-w-[68ch] text-read break-words whitespace-pre-wrap">
        {draft.text}
      </div>
    );
  return (
    <div data-inline onClick={click} onKeyDown={arrows} className="max-w-[68ch] text-read break-words whitespace-pre-wrap">
      {gapsAt(0)}
      {pieces(draft.text, words).map(({ gap, word }, i) => {
        if (!word) return gap;
        const original = word.read === null ? undefined : reading.words[word.read];
        const open = needsCheck(word, reading.words, draft.checked);
        const on = selected?.missing === null && selected.at === word.start;
        const look = `${open ? "mark-check" : original?.alt && original.alt !== word.text && !draft.checked.has(word.read!) ? "mark-differs" : ""} ${on ? "mark-selected" : ""}`;
        return (
          <span key={i}>
            {gap}
            {original?.u || original?.alt ? (
              <button type="button" data-word={i} tabIndex={entry?.at === word.start ? 0 : -1} aria-label={open ? `${word.text}, to check` : undefined} className={`cursor-pointer text-left [font:inherit] ${look}`}>
                {word.text}
              </button>
            ) : (
              <span data-word={i} className={`cursor-pointer hover:text-pen ${look}`}>
                {word.text}
              </span>
            )}
            {gapsAt(word.end)}
          </span>
        );
      })}
    </div>
  );
});

function Legend() {
  return (
    <ul className="mt-5 space-y-1 text-note text-graphite">
      <li>
        <span className="mark-check mr-1 px-0.5 text-ink">Highlighted</span> The reading is doubtful. Compare it with the page.
      </li>
      <li>
        <span className="mark-differs mr-1 text-ink">Dotted line</span> The two readers saw different words. Select it to see the other one, which can reveal a spelling mistake.
      </li>
      <li>You can click any other word to change it, in the text or on the page image.</li>
    </ul>
  );
}
