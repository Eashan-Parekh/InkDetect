import { Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useLocation } from "wouter";
import { type Assignment, api } from "../lib/api";
import { plural, until } from "../lib/format";
import { message } from "../lib/hooks";
import { Button, Dialog, Field, Notice } from "./ui";

/** One request at a time, with its error kept until the next try. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = async (work: () => Promise<unknown>) => {
    if (busy) return false;
    setBusy(true);
    setError(null);
    try {
      await work();
      return true;
    } catch (e) {
      setError(message(e));
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { busy, error, run, clear: () => setError(null) };
}

export function DeleteAssignment({ a, small }: { a: Pick<Assignment, "id" | "title">; small?: boolean }) {
  const [open, setOpen] = useState(false);
  const [, go] = useLocation();
  const action = useAction();
  return (
    <>
      <Button look="quiet" small={small} onClick={() => (action.clear(), setOpen(true))} className="!text-brick hover:!bg-brick-wash">
        <Trash2 size={17} aria-hidden />
        Delete assignment
      </Button>
      <Dialog
        open={open}
        title="Delete this assignment?"
        onClose={() => setOpen(false)}
        actions={
          <>
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button look="danger" busy={action.busy && "Deleting"} onClick={async () => (await action.run(() => api.remove(a.id))) && go("/")}>
              Delete assignment
            </Button>
          </>
        }
      >
        <p>
          The images, text and report of <strong className="font-semibold">{a.title}</strong> will be removed from this Mac, and so will any passage of it quoted in other reports. This cannot be undone.
        </p>
        <p className="text-note text-graphite">PDFs you have exported and Time Machine backups are not affected.</p>
        {action.error && <Notice tone="error" title={action.error} />}
      </Dialog>
    </>
  );
}

export function EditDetails({ a, onSaved }: { a: Assignment; onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button look="quiet" small onClick={() => setOpen(true)}>
        Edit details
      </Button>
      {open && <DetailsForm a={a} onClose={() => setOpen(false)} onSaved={onSaved} />}
    </>
  );
}

function DetailsForm({ a, onClose, onSaved }: { a: Assignment; onClose: () => void; onSaved: () => void }) {
  const [draft, setDraft] = useState({ title: a.title, student: a.student, prompt: a.prompt });
  const [missing, setMissing] = useState(false);
  const action = useAction();
  const save = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!draft.title.trim()) return setMissing(true);
    if (await action.run(() => api.update(a.id, draft))) {
      onSaved();
      onClose();
    }
  };
  return (
    <Dialog
      open
      title="Assignment details"
      onClose={onClose}
      actions={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button look="primary" busy={action.busy && "Saving"} onClick={() => void save()}>
            Save details
          </Button>
        </>
      }
    >
      <form onSubmit={save} className="space-y-4">
        <Field label="Title" error={missing && !draft.title.trim() ? "Give the assignment a title." : null}>
          {(p) => <input {...p} value={draft.title} maxLength={200} onChange={(e) => setDraft({ ...draft, title: e.target.value })} />}
        </Field>
        <Field label="Student label">{(p) => <input {...p} value={draft.student} maxLength={200} onChange={(e) => setDraft({ ...draft, student: e.target.value })} />}</Field>
        <Field label="Assignment question" hint="Changing this marks an existing report as out of date.">
          {(p) => <textarea {...p} rows={4} value={draft.prompt} maxLength={20000} onChange={(e) => setDraft({ ...draft, prompt: e.target.value })} />}
        </Field>
        <button type="submit" hidden />
        {action.error && <Notice tone="error" title={action.error} />}
      </form>
    </Dialog>
  );
}

/** When the images go, and a way to remove them sooner. */
export function Originals({ a, onChange }: { a: Assignment; onChange: () => void }) {
  const [open, setOpen] = useState(false);
  const action = useAction();
  if (a.originals_deleted_at) return <p className="text-note text-graphite">The original images have been deleted. The text and report are kept.</p>;
  return (
    <p className="text-note text-graphite" data-inline>
      {a.originals_due_at ? `The original images will be deleted ${until(a.originals_due_at)}.` : "The original images are kept until you delete them."}{" "}
      <button type="button" className="link" onClick={() => setOpen(true)}>
        Delete them now
      </button>
      <Dialog
        open={open}
        title="Delete the original images?"
        onClose={() => setOpen(false)}
        actions={
          <>
            <Button onClick={() => setOpen(false)}>Cancel</Button>
            <Button look="danger" busy={action.busy && "Deleting"} onClick={async () => (await action.run(() => api.removeOriginals(a.id))) && (setOpen(false), onChange())}>
              Delete images
            </Button>
          </>
        }
      >
        <p className="text-ui text-ink">{plural(a.pages, "page image")} will be removed. You keep the text and the report, but you can no longer compare the text with the page. This cannot be undone.</p>
        {action.error && <Notice tone="error" title={action.error} />}
      </Dialog>
    </p>
  );
}
