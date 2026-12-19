import { CircleAlert, CircleCheck } from "lucide-react";
import { type ReactNode, useState } from "react";
import { useAction } from "../components/AssignmentTools";
import { Button, Dialog, Field, Notice, Skeleton } from "../components/ui";
import { api, type Settings } from "../lib/api";
import { percent, plural, size } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";

const PERIODS = [1, 3, 7, 14, 30, 90, 0];
const period = (d: number) => (d ? `After ${plural(d, "day")}` : "Only when I delete them");

export function SettingsScreen() {
  useTitle("Settings");
  const { data: s, error, refresh } = useData(api.settings, "settings");
  return (
    <>
      <h1 className="text-title">Settings</h1>
      {error && (
        <div className="mt-6">
          <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} />
        </div>
      )}
      {!s && !error && (
        <div className="mt-8">
          <Skeleton lines={8} />
        </div>
      )}
      {s && (
        <div className="mt-8 divide-y divide-edge/50">
          <Retention s={s} onSaved={refresh} />
          <Group title="Storage">
            <dl className="sheet divide-y divide-rule">
              <Line name="Original images and files" value={size(s.storage.originals)} />
              <Line name="Text, reports and references" value={size(s.storage.database)} />
              <Line name="Installed models" value={size(s.storage.models)} />
            </dl>
            <p className="mt-3 text-note break-words text-graphite">Student work is stored in {s.folder}. To delete one assignment with everything in it, open it and choose Delete assignment.</p>
          </Group>
          <Group title="Installed models" note="They run on this Mac and never connect to the internet.">
            {s.models.some((m) => !m.installed) && (
              <div className="mb-3">
                <Notice title="Something is not installed">InkDetect still works, but with less. To install what is missing, run scripts/setup.sh in the InkDetect folder, then start InkDetect again.</Notice>
              </div>
            )}
            <ul className="sheet divide-y divide-rule">
              {s.models.map((m) => (
                <li key={m.name} className="flex items-start gap-3 px-5 py-3.5">
                  {m.installed ? <CircleCheck size={19} aria-hidden className="mt-0.5 shrink-0 text-ink" /> : <CircleAlert size={19} aria-hidden className="mt-0.5 shrink-0 text-amber" />}
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold break-words">{m.name}</p>
                    <p className="text-graphite">{m.purpose}</p>
                  </div>
                  <p className="shrink-0 text-right text-note text-graphite tabular-nums">
                    {m.installed ? (m.bytes ? size(m.bytes) : "Part of macOS") : "Not installed"}
                    {m.bytes > 0 && <span className="block">{m.license}</span>}
                  </p>
                </li>
              ))}
            </ul>
          </Group>
          <Accuracy s={s} />
          <p className="py-6 text-note text-graphite">InkDetect {s.version}</p>
        </div>
      )}
    </>
  );
}

function Group({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <section className="grid gap-x-12 gap-y-4 py-8 first:pt-0 lg:grid-cols-[17rem_minmax(0,44rem)]">
      <div>
        <h2 className="text-head">{title}</h2>
        {note && <p className="mt-1 text-graphite">{note}</p>}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}

function Line({ name, value }: { name: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-6 px-5 py-3">
      <dt>{name}</dt>
      <dd className="font-semibold tabular-nums">{value}</dd>
    </div>
  );
}

function Retention({ s, onSaved }: { s: Settings; onSaved: () => void }) {
  const [asking, setAsking] = useState<number | null>(null);
  const [saved, setSaved] = useState(false);
  const action = useAction();
  const save = async (days: number) => {
    setSaved(false);
    if (!(await action.run(() => api.saveSettings(days)))) return;
    setAsking(null);
    setSaved(true);
    onSaved();
  };
  const now = s.retention_days;
  const choices = PERIODS.includes(now) ? PERIODS : [...PERIODS, now].sort((a, b) => (a || 9999) - (b || 9999));
  const choose = (days: number) => (days && (!now || days < now) ? (setSaved(false), setAsking(days)) : void save(days));
  return (
    <Group title="Original images" note="Photos, scans and PDFs you add.">
      <Field label="Delete original images" hint="Text and reports are kept until you delete them yourself.">
        {(p) => (
          <select {...p} className={`${p.className} max-w-xs`} value={now} disabled={action.busy} onChange={(e) => choose(Number(e.target.value))}>
            {choices.map((d) => (
              <option key={d} value={d}>
                {period(d)}
              </option>
            ))}
          </select>
        )}
      </Field>
      <p role="status" className="mt-2 min-h-6 text-graphite">
        {saved && "Saved"}
      </p>
      {action.error && asking === null && <Notice tone="error" title={action.error} />}
      <Dialog
        open={asking !== null}
        title="Use a shorter period?"
        onClose={() => setAsking(null)}
        actions={
          <>
            <Button onClick={() => setAsking(null)}>Cancel</Button>
            <Button look="danger" busy={action.busy && "Saving"} onClick={() => void save(asking!)}>
              Shorten and delete
            </Button>
          </>
        }
      >
        <p>Original images older than {plural(asking ?? 0, "day")} will be deleted right away. This cannot be undone. Their text and reports are kept.</p>
        {action.error && <Notice tone="error" title={action.error} />}
      </Dialog>
    </Group>
  );
}

function Accuracy({ s }: { s: Settings }) {
  const a = s.accuracy;
  const rows = s.detector.lengths.flatMap((l) => l.levels.map((x) => ({ ...x, words: l.words })));
  return (
    <Group title="How accurate it is" note="Measured on pages and essays that were kept apart until the settings were final.">
      <div className="space-y-8">
        <section>
          <h3 className="font-semibold">Reading handwriting</h3>
          {a.handwriting_cer !== undefined ? (
            <>
              <p className="mt-1">
                On {a.pages_tested} legible handwritten pages, {a.handwriting_cer}% of letters were wrong before any checking.{" "}
                {a.handwriting_target_met ? `The target was ${a.handwriting_target}%.` : `This misses the target of ${a.handwriting_target}%, so always check the highlighted words.`}
              </p>
              <p className="mt-1 text-graphite">
                {a.errors_marked}% of the wrong words were highlighted for checking. So were {a.correct_marked}% of the words that were right.
                {a.words_left_out !== undefined && ` ${a.words_left_out}% of the words on the page were left out, mostly without a mark.`}
              </p>
            </>
          ) : (
            <p className="mt-1 text-graphite">No results are stored.</p>
          )}
        </section>
        <section>
          <h3 className="font-semibold">AI-writing indicators</h3>
          {s.detector.enabled && rows.length ? (
            <>
              <p className="mt-1">A result is only given in the conditions marked "used" below. Everywhere else the report says there is not enough reliable evidence.</p>
              <div className="sheet mt-3 overflow-x-auto" data-scrolls tabIndex={0} role="group" aria-label="Detector results, scrollable">
                <table className="w-full min-w-[36rem] text-left tabular-nums">
                  <thead className="text-note text-graphite">
                    <tr className="border-b border-rule">
                      <th className="px-5 py-2.5 font-normal">Length</th>
                      <th className="px-3 py-2.5 font-normal">Words likely wrong</th>
                      <th className="px-3 py-2.5 font-normal">Students wrongly marked</th>
                      <th className="px-3 py-2.5 font-normal">AI text found</th>
                      <th className="px-5 py-2.5 font-normal">Used</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((x) => (
                      <tr key={`${x.words}-${x.max_wrong}`} className={`border-rule not-first:border-t ${x.passed ? "" : "text-graphite"}`}>
                        <td className="px-5 py-2">{x.words}+ words</td>
                        <td className="px-3 py-2">Up to {percent(x.max_wrong, 0)}</td>
                        <td className="px-3 py-2">
                          {percent(x.fpr, 2)} <span className="text-note text-graphite">(up to {percent(x.fpr_ci[1], 2)})</span>
                        </td>
                        <td className="px-3 py-2">{x.tpr === null ? "Not tested" : percent(x.tpr, 0)}</td>
                        <td className="px-5 py-2 font-semibold">{x.passed ? (x.limited ? "Used, limited" : "Used") : "Not used"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {s.detector.newer_ai && (
                <p className="mt-3">
                  The AI text in this table came from a model kept out of the setup. In a small test with essays by a newer AI model, {s.detector.newer_ai.found} of {s.detector.newer_ai.n} were found.
                </p>
              )}
            </>
          ) : (
            <p className="mt-1">Switched off, because the detector did not stay within its error limits in testing. Reports say "Not enough reliable evidence to assess."</p>
          )}
        </section>
      </div>
    </Group>
  );
}
