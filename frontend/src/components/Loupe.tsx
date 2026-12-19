import { ChevronLeft, ChevronRight, X } from "lucide-react";
import { type KeyboardEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { Box } from "../lib/api";
import { crop } from "../lib/loupe";
import { Button } from "./ui";

interface Strip {
  src: string;
  size: { width: number; height: number };
  box: Box;
  exact: boolean;
}

const HEIGHT = 108;

/** The line of the page that a word came from, magnified, with the word outlined. */
function PageStrip({ strip, label }: { strip: Strip; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [broken, setBroken] = useState(false);
  useLayoutEffect(() => {
    const el = ref.current!;
    const measure = () => setWidth(el.clientWidth);
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    return () => watch.disconnect();
  }, []);
  const c = width ? crop(strip.box, strip.size, { width, height: HEIGHT }) : null;
  return (
    <div ref={ref} role="img" aria-label={label} className="relative overflow-hidden bg-desk" style={{ height: HEIGHT }}>
      {c && !broken && (
        <>
          <img src={strip.src} alt="" draggable={false} onError={() => setBroken(true)} className="absolute max-w-none" style={{ width: c.width, height: c.height, left: c.x, top: c.y }} />
          <span
            className={`absolute rounded-control border-2 border-pen ${strip.exact ? "" : "border-dashed"}`}
            style={{ left: c.word.left - 6, top: c.word.top - 5, width: c.word.width + 12, height: c.word.height + 10 }}
          />
        </>
      )}
      {broken && <p className="grid h-full place-items-center px-4 text-note text-graphite">The page image could not be loaded.</p>}
    </div>
  );
}

export interface LoupeWord {
  /** Changes when another word is selected. */
  key: string;
  text: string;
  /** What was first read here, when the text has been changed since. */
  original: string | null;
  /** The other reader's version. */
  alt: string | null;
  doubtful: boolean;
  /** Words that only one reader saw, offered for adding. */
  gap: string | null;
  strip: Strip | null;
  noStrip: string;
}

interface Props {
  word: LoupeWord;
  count: string;
  onCommit: (text: string) => void;
  onAdd: (text: string) => void;
  onDismiss: () => void;
  onStep: (step: 1 | -1) => void;
  onClose: () => void;
}

/** Compare one word with the page, then keep or replace it. */
export function Loupe({ word, count, onCommit, onAdd, onDismiss, onStep, onClose }: Props) {
  const start = word.gap ?? word.text;
  const [value, setValue] = useState(start);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    setValue(start);
    input.current?.focus({ preventScroll: true });
    input.current?.select();
  }, [word.key, start]);

  const gap = word.gap !== null;
  const same = value.trim() === word.text;
  const commit = (text = value) => (gap ? (text.trim() ? onAdd(text) : onDismiss()) : onCommit(text));
  const keys = (e: KeyboardEvent) => {
    if (e.nativeEvent.isComposing) return;
    const act = { Enter: () => commit(), Escape: onClose, ArrowDown: () => onStep(1), ArrowUp: () => onStep(-1) }[e.key];
    if (!act) return;
    e.preventDefault();
    act();
  };
  const choice = "rounded-control border border-edge bg-sheet px-2.5 min-h-9 max-md:min-h-11 font-semibold text-ink hover:border-pen hover:text-pen";

  return (
    <section aria-label="Selected word" className="overflow-hidden rounded-control border border-edge bg-sheet shadow-lift">
      {word.strip ? <PageStrip strip={word.strip} label={`This word on the page${word.strip.exact ? "" : ", position estimated"}`} /> : <p className="border-b border-rule bg-desk/60 px-4 py-3 text-note text-graphite">{word.noStrip}</p>}
      <div className="flex flex-wrap items-center gap-2 px-3 pt-3 sm:px-4">
        <input
          ref={input}
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={keys}
          aria-label={gap ? "Words that may be missing here" : "Text of this word"}
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
          spellCheck={false}
          className="h-11 min-w-0 flex-1 basis-40 rounded-control border border-edge bg-sheet px-3 text-read font-semibold focus-visible:outline-offset-0"
        />
        <Button look="primary" onClick={() => commit()}>
          {gap ? (value.trim() ? "Add to text" : "Nothing missing") : same ? "Keep" : value.trim() ? "Replace" : "Remove word"}
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 px-3 pt-1.5 pb-2 text-note text-graphite sm:px-4">
        {gap && (
          <>
            <span className="max-md:hidden">Only one reader saw these words.</span>
            <button type="button" className={choice} onClick={onDismiss}>
              No, leave them out
            </button>
          </>
        )}
        {word.alt && word.alt !== word.text && (
          <span className="flex items-center gap-2">
            The other reader saw
            <button type="button" className={choice} onClick={() => commit(word.alt!)}>
              {word.alt}
            </button>
          </span>
        )}
        {word.original !== null && (
          <span className="flex items-center gap-2">
            First read as
            <button type="button" className={choice} onClick={() => commit(word.original!)}>
              {word.original}
            </button>
          </span>
        )}
        <div className="-mr-2 ml-auto flex items-center">
          <span className="mr-2 tabular-nums">{count}</span>
          <Step label="Previous word" onClick={() => onStep(-1)} icon={<ChevronLeft size={20} aria-hidden />} />
          <Step label="Next word" onClick={() => onStep(1)} icon={<ChevronRight size={20} aria-hidden />} />
          <Step label="Close" onClick={onClose} icon={<X size={19} aria-hidden />} />
        </div>
        <span className="hidden basis-full pb-1 md:block">Return keeps or replaces the word and moves on. The up and down arrows move without changing anything.</span>
      </div>
    </section>
  );
}

function Step({ label, icon, onClick }: { label: string; icon: React.ReactNode; onClick: () => void }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick} className="grid size-11 place-items-center rounded-control text-graphite hover:bg-desk hover:text-ink">
      {icon}
    </button>
  );
}
