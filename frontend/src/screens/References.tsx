import { FileUp, Trash2 } from "lucide-react";
import { type FormEvent, useRef, useState } from "react";
import { useAction } from "../components/AssignmentTools";
import { Button, Dialog, Field, Notice, Skeleton } from "../components/ui";
import { api, type Source } from "../lib/api";
import { plural, when } from "../lib/format";
import { useData, useTitle } from "../lib/hooks";

export function References() {
  useTitle("References");
  const { data, error, refresh } = useData(api.sources, "sources");
  return (
    <>
      <h1 className="text-title">References</h1>
      <p className="mt-1 max-w-[68ch] text-graphite">New work is compared with these texts and with the other assignments on this Mac. Add the reading passage, a model answer, or a web page you suspect was used. The internet is never searched.</p>
      {error && (
        <div className="mt-6">
          <Notice tone="error" title={error.message} action={<Button onClick={refresh}>Try again</Button>} />
        </div>
      )}
      <div className="mt-8 grid gap-x-12 gap-y-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        <Add onAdded={refresh} />
        <section aria-labelledby="stored">
          <h2 id="stored" className="text-head">
            On this Mac {data && <span className="font-normal text-graphite tabular-nums">{data.length}</span>}
          </h2>
          {!data && !error && <Skeleton lines={4} />}
          {data && !data.length && <p className="mt-3 max-w-[50ch]">No references yet. Without any, new work is only compared with your other assignments.</p>}
          {data && data.length > 0 && (
            <ul className="sheet mt-3 divide-y divide-rule">
              {data.map((s) => (
                <Item key={s.id} s={s} onRemoved={refresh} />
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}

function Add({ onAdded }: { onAdded: () => void }) {
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [tried, setTried] = useState(false);
  const [added, setAdded] = useState<string | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const paste = useAction();
  const upload = useAction();
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setTried(true);
    setAdded(null);
    if (!title.trim() || !text.trim()) return;
    const done = await paste.run(() => api.addSource(title, text));
    if (!done) return;
    setAdded(title.trim());
    setTitle("");
    setText("");
    setTried(false);
    onAdded();
  };
  const pick = async (f: File | undefined) => {
    if (!f) return;
    setAdded(null);
    if (await upload.run(async () => setAdded((await api.addSourceFile(f)).title))) onAdded();
  };
  return (
    <section aria-labelledby="add">
      <h2 id="add" className="text-head">
        Add a reference
      </h2>
      <form onSubmit={submit} noValidate className="mt-4 space-y-5">
        <Field label="Title" error={tried && !title.trim() ? "Give the reference a title." : null}>
          {(p) => <input {...p} value={title} maxLength={200} autoComplete="off" onChange={(e) => setTitle(e.target.value)} />}
        </Field>
        <Field label="Text" hint="Paste the passage or page." error={tried && !text.trim() ? "Paste the text of the reference." : null}>
          {(p) => <textarea {...p} value={text} rows={8} onChange={(e) => setText(e.target.value)} />}
        </Field>
        {paste.error && <Notice tone="error" title={paste.error} />}
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" look="primary" busy={paste.busy && "Adding"}>
            Add reference
          </Button>
          <input ref={file} type="file" accept=".pdf,.txt,.md,application/pdf,text/plain" className="sr-only" tabIndex={-1} aria-label="Reference file" onChange={(e) => (void pick(e.target.files?.[0]), (e.target.value = ""))} />
          <Button busy={upload.busy && "Reading the file"} onClick={() => file.current?.click()}>
            <FileUp size={18} aria-hidden />
            Add from a PDF or text file
          </Button>
        </div>
        {upload.error && <Notice tone="error" title={upload.error} />}
        <p role="status" className="min-h-6">
          {added && `Added "${added}". New reports will be compared with it.`}
        </p>
      </form>
    </section>
  );
}

function Item({ s, onRemoved }: { s: Source; onRemoved: () => void }) {
  const [open, setOpen] = useState(false);
  const action = useAction();
  return (
    <li className="flex items-start gap-4 px-5 py-4">
      <div className="min-w-0 flex-1">
        <h3 className="font-semibold break-words">{s.title}</h3>
        <p className="text-note text-graphite">
          {plural(s.words, "word")}, added {when(s.created_at).replace(/^(Today|Yesterday)/, (d) => d.toLowerCase())}
        </p>
        <p className="mt-1 line-clamp-2 text-note break-words">{s.preview}</p>
      </div>
      <button type="button" aria-label={`Remove ${s.title}`} title="Remove" onClick={() => setOpen(true)} className="grid size-10 shrink-0 place-items-center rounded-control text-graphite hover:bg-brick-wash hover:text-brick max-md:size-11">
        <Trash2 size={18} aria-hidden />
      </button>
      <Dialog
        open={open}
        title="Remove this reference?"
        onClose={() => setOpen(false)}
        actions={
          <>
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button look="danger" busy={action.busy && "Removing"} onClick={async () => (await action.run(() => api.removeSource(s.id))) && onRemoved()}>
              Remove reference
            </Button>
          </>
        }
      >
        <p>
          <strong className="font-semibold">{s.title}</strong> will no longer be compared with new work. Passages of it quoted in existing reports are removed too.
        </p>
        {action.error && <Notice tone="error" title={action.error} />}
      </Dialog>
    </li>
  );
}
