import { ZoomIn, ZoomOut } from "lucide-react";
import { type MouseEvent, useEffect, useRef, useState } from "react";
import { api, type Box, type Page } from "../lib/api";
import { wordAt } from "../lib/place";
import { Button } from "./ui";

interface Props {
  assignment: string;
  pages: Page[];
  current: number;
  onPage: (index: number) => void;
  marks: Box[];
  selected: { box: Box; exact: boolean } | null;
  onWord: (readIndex: number) => void;
  deleted: boolean;
}

const at = (b: Box, pad = 0) => ({ left: `${(b[0] - pad) * 100}%`, top: `${(b[1] - pad * 0.6) * 100}%`, width: `${(b[2] - b[0] + 2 * pad) * 100}%`, height: `${(b[3] - b[1] + 1.2 * pad) * 100}%` });

/** The photographed page, with the same highlighter marks as the text. */
export function PageImage({ assignment, pages, current, onPage, marks, selected, onWord, deleted }: Props) {
  const page = pages[current];
  const scroller = useRef<HTMLDivElement>(null);
  const spot = useRef<HTMLSpanElement>(null);
  const [large, setLarge] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);

  // Bring the selected word to the middle of this pane, without moving the rest of the window.
  const key = selected?.box.join();
  useEffect(() => {
    const pane = scroller.current;
    const mark = spot.current;
    if (!pane || !mark) return;
    const p = pane.getBoundingClientRect();
    const m = mark.getBoundingClientRect();
    if (m.top > p.top + 40 && m.bottom < p.bottom - 40 && m.left > p.left && m.right < p.right) return;
    const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    pane.scrollBy({ top: m.top - p.top - p.height / 2, left: m.left - p.left - p.width / 2, behavior: calm ? "instant" : "smooth" });
  }, [key, current, large]);

  if (!page) return null;
  const click = (e: MouseEvent<HTMLDivElement>) => {
    if (!page.reading) return;
    const r = e.currentTarget.getBoundingClientRect();
    const hit = wordAt(page.reading.words, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height);
    if (hit !== null) onWord(hit);
  };
  return (
    <section aria-label="Page image" className="flex h-full min-h-0 flex-col">
      <div className="flex min-h-11 items-center justify-between gap-3 pb-2">
        {pages.length > 1 ? (
          <div className="flex min-w-0 gap-1 overflow-x-auto p-1 -m-1" data-scrolls>
            {pages.map((p, i) => (
              <button
                key={p.id}
                type="button"
                aria-pressed={i === current}
                onClick={() => onPage(i)}
                className={`h-9 max-md:h-11 shrink-0 rounded-control px-3 tabular-nums transition-colors ${i === current ? "bg-ink text-white" : "text-ink hover:bg-desk-deep"}`}
              >
                Page {i + 1}
              </button>
            ))}
          </div>
        ) : (
          <span />
        )}
        {page.has_image && (
          <Button look="quiet" small onClick={() => setLarge(!large)}>
            {large ? <ZoomOut size={17} aria-hidden /> : <ZoomIn size={17} aria-hidden />}
            {large ? "Fit width" : "Enlarge"}
          </Button>
        )}
      </div>
      {page.has_image && failed !== page.id ? (
        <div ref={scroller} tabIndex={0} role="group" aria-label={`Page ${current + 1}, scrollable`} data-scrolls className="sheet relative min-h-0 flex-1 overflow-auto overscroll-contain">
          <div className={`relative ${page.reading ? "cursor-pointer" : ""}`} style={{ width: large ? "190%" : "100%", aspectRatio: page.width && page.height ? `${page.width} / ${page.height}` : undefined }} onClick={click}>
            <img src={api.image(assignment, page.id)} alt={`Page ${current + 1} of the student's work`} className="block w-full" onError={() => setFailed(page.id)} />
            {marks.map((b) => (
              <span key={b.join()} aria-hidden className="pointer-events-none absolute rounded-sheet bg-highlighter mix-blend-multiply" style={at(b, 0.002)} />
            ))}
            {selected && <span ref={spot} data-testid="word-on-page" aria-hidden className={`pointer-events-none absolute rounded-sheet border-[3px] border-pen ${selected.exact ? "" : "border-dashed"}`} style={at(selected.box, 0.005)} />}
          </div>
        </div>
      ) : (
        <div className="grid flex-1 place-items-center rounded-control border border-dashed border-edge px-6 py-16 text-center text-graphite">
          <p className="max-w-[36ch]">{deleted ? "The original images have been deleted, so the text can no longer be compared with the page." : "There is no image for this page."}</p>
        </div>
      )}
    </section>
  );
}
