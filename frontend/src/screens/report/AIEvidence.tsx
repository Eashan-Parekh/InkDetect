import { ChevronRight } from "lucide-react";
import type { Report } from "../../lib/api";
import { percent } from "../../lib/format";
import { AIResult } from "../Report";

const range = ([a, b]: [number, number]) => `${percent(a)} to ${percent(b)}`;

export function AIEvidence({ r }: { r: Report }) {
  const x = r.ai.technical;
  return (
    <div className="grid gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
      <div className="space-y-9">
        <section aria-labelledby="ai-result">
          <h2 id="ai-result" className="sr-only">
            Result
          </h2>
          <div className="sheet px-5 py-6 sm:px-7">
            <AIResult r={r} />
          </div>
        </section>
        {x ? (
          <section>
            <h2 className="text-head">How often this is wrong</h2>
            <p className="mt-2 max-w-[65ch]">
              InkDetect's limit was set on one group of student essays and tested on essays it had never seen, written by students before AI writing tools were common. These are the results for texts cut to {x.tested_length} words, with up to {percent(x.tested_wrong_words, 0)} of the words misread. That is the nearest tested length that is not longer than this text.
            </p>
            <dl className="sheet mt-4 divide-y divide-rule">
              <Rate name="Student essays wrongly marked as having indicators" value={percent(x.false_positive_rate)} range={range(x.false_positive_interval)} />
              {x.catch_rate !== null && <Rate name="Unedited essays found from an AI model kept out of the setup" value={percent(x.catch_rate, 0)} range={x.catch_interval ? `${percent(x.catch_interval[0], 0)} to ${percent(x.catch_interval[1], 0)}` : undefined} />}
              {x.newer_ai && <Rate name={`Unedited essays found from a newer AI model (a small test of ${x.newer_ai.n})`} value={percent(x.newer_ai.found / x.newer_ai.n, 0)} range={`${percent(x.newer_ai.ci[0], 0)} to ${percent(x.newer_ai.ci[1], 0)}`} />}
            </dl>
            <p className="mt-3 max-w-[65ch] text-graphite">The second figure in each row is the range within which the true rate probably lies. None of these figures is the chance that this student used AI. That depends on things no detector can see.</p>
          </section>
        ) : (
          <section>
            <h2 className="text-head">Why there is no result</h2>
            <p className="mt-2 max-w-[65ch]">A result is only given when the detector was tested on similar text and stayed within strict error limits. Outside those conditions it would be a guess, and a guess could harm a student. So nothing is calculated or stored.</p>
          </section>
        )}
        {x && (
          <details className="group sheet px-5 sm:px-7">
            <summary className="-mx-2 my-2 flex min-h-11 items-center rounded-control px-2 font-semibold text-pen hover:text-pen-deep"><ChevronRight size={19} aria-hidden className="-ml-1 mr-1.5 transition-transform group-open:rotate-90" />Technical details</summary>
            <div className="pb-6">
              <p className="max-w-[65ch] text-note text-graphite">The raw score is only useful for checking how InkDetect works. It is not a percentage or a probability.</p>
              <dl className="mt-4 grid gap-x-8 gap-y-2 text-note sm:grid-cols-[max-content_minmax(0,1fr)]">
                {(
                  [
                    ["Raw score", x.score.toFixed(2)],
                    ["Indicators are reported from", x.threshold.toFixed(2)],
                    ["Mixed signals are reported from", x.mixed_from.toFixed(2)],
                    ["Wrongly marked at this limit", `${percent(x.false_positive_rate, 2)} (${percent(x.false_positive_interval[0], 2)} to ${percent(x.false_positive_interval[1], 2)})`],
                    ["Parts of the text scored", String(x.sections)],
                    ["Tested length", `${x.tested_length} words`],
                    ["Detector", x.detector],
                    ["Calibration", x.calibration],
                  ] as const
                ).map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="text-graphite">{k}</dt>
                    <dd className="break-words tabular-nums max-sm:mb-2">{v}</dd>
                  </div>
                ))}
              </dl>
            </div>
          </details>
        )}
      </div>
      <aside className="space-y-8" aria-label="Before drawing a conclusion">
        <section>
          <h2 className="text-head">What can look like AI writing</h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 marker:text-edge">
            <li>A plain, careful style.</li>
            <li>A structure the class was taught, such as a five-paragraph essay.</li>
            <li>Heavy use of a grammar checker or translation tool.</li>
          </ul>
          <p className="mt-2 text-graphite">These are known concerns, not results of our own tests. In testing, essays by English learners were not marked more often than others.</p>
        </section>
        <section>
          <h2 className="text-head">What it cannot see</h2>
          <ul className="mt-2 list-disc space-y-1.5 pl-5 marker:text-edge">
            <li>Some AI text that was edited or reworded, above all in short pieces.</li>
            <li>Some AI text with reading mistakes left in it, because they hide it.</li>
            <li>Much of the writing by AI models newer than the detector. Finding nothing does not show that a person wrote it.</li>
            <li>Which sentences came from where. InkDetect only looks at the whole text, so it marks no passages.</li>
            <li>Whether any help was allowed.</li>
          </ul>
        </section>
      </aside>
    </div>
  );
}

function Rate({ name, value, range }: { name: string; value: string; range?: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-5 py-3.5 sm:px-7">
      <dt className="min-w-0 flex-1 basis-56">{name}</dt>
      <dd className="tabular-nums">
        <span className="text-lead font-semibold">{value}</span>
        {range && <span className="ml-3 text-note text-graphite">{range}</span>}
      </dd>
    </div>
  );
}
