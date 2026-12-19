import { ArrowDown, ArrowUp, FileText, ImagePlus, X } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useLocation } from "wouter";
import { DropZone } from "../components/DropZone";
import { Button, Field, Notice, Progress } from "../components/ui";
import { ApiError, api } from "../lib/api";
import { dropped } from "../lib/dropped";
import { ACCEPT, addFiles, move, type Refused, titleFrom } from "../lib/files";
import { plural, size } from "../lib/format";
import { message, useTitle } from "../lib/hooks";

export function NewAssignment() {
  useTitle("Add an assignment");
  const [, go] = useLocation();
  const [files, setFiles] = useState<File[]>([]);
  const [refused, setRefused] = useState<Refused[]>([]);
  const [title, setTitle] = useState("");
  const [student, setStudent] = useState("");
  const [prompt, setPrompt] = useState("");
  const [share, setShare] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const abort = useRef<AbortController | null>(null);
  const input = useRef<HTMLInputElement>(null);

  const add = (more: File[]) => {
    const result = addFiles(files, more);
    setFiles(result.files);
    setRefused(result.refused);
    setProblem(null);
  };
  useEffect(() => {
    const waiting = dropped.take();
    if (waiting.length) add(waiting);
    return () => abort.current?.abort();
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (share !== null) return;
    if (!files.length) {
      setProblem("Choose at least one photo or PDF first.");
      return;
    }
    setProblem(null);
    setRefused([]);
    setShare(0);
    abort.current = new AbortController();
    try {
      const made = await api.create(files, { title: title || titleFrom(files) || `Assignment, ${new Date().toLocaleDateString("en-US", { day: "numeric", month: "long" })}`, student, prompt }, setShare, abort.current.signal);
      go(`/a/${made.id}`);
    } catch (error) {
      if (!(error instanceof ApiError && error.message === "Upload cancelled.")) setProblem(message(error));
      setShare(null);
    }
  };
  const uploading = share !== null;

  return (
    <DropZone label="Drop to add these pages" onFiles={(more) => !uploading && add(more)}>
      <h1 className="text-title">Add an assignment</h1>
      <form onSubmit={submit} noValidate className="mt-7 grid gap-x-12 gap-y-8 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <section aria-labelledby="pages-title">
          <h2 id="pages-title" className="text-head">
            Pages
          </h2>
          <p className="mt-1 max-w-[60ch] text-graphite">Photos (JPEG, PNG, HEIC, WebP, TIFF) or PDFs, up to 60 pages. Lay the page flat in even light and fill the frame.</p>
          {(problem || refused.length > 0) && (
            <div className="mt-4">
              <Notice tone="error" title={problem ?? `${plural(refused.length, "file was", "files were")} not added`}>
                {!problem && (
                  <ul>
                    {refused.map((r) => (
                      <li key={r.name}>
                        <span className="font-semibold break-all">{r.name}:</span> {r.why}
                      </li>
                    ))}
                  </ul>
                )}
              </Notice>
            </div>
          )}
          {files.length > 0 && (
            <ol aria-label="Pages to upload" className="sheet mt-4 divide-y divide-rule">
              {files.map((file, i) => (
                <Page key={`${file.name}-${file.size}-${file.lastModified}`} file={file} index={i} count={files.length} disabled={uploading} onMove={(to) => setFiles(move(files, i, to))} onRemove={() => setFiles(files.filter((f) => f !== file))} />
              ))}
            </ol>
          )}
          <div className={`mt-4 rounded-control border-2 border-dashed border-edge text-center transition-colors focus-within:border-pen hover:border-pen ${files.length ? "px-4 py-4" : "px-6 py-14 lg:py-28"}`}>
            <input ref={input} id="files" type="file" multiple accept={ACCEPT} disabled={uploading} aria-label="Choose photos or PDFs" className="sr-only" tabIndex={-1} onChange={(e) => (add([...(e.target.files ?? [])]), (e.target.value = ""))} />
            <Button onClick={() => input.current?.click()} disabled={uploading}>
              <ImagePlus size={18} aria-hidden />
              {files.length ? "Add more pages" : "Choose photos or PDFs"}
            </Button>
            {!files.length && <p className="mt-3 text-graphite">or drop them anywhere on this page</p>}
          </div>
        </section>

        <section aria-labelledby="details-title" className="space-y-6">
          <h2 id="details-title" className="text-head">
            Details
          </h2>
          <Field label="Title" hint="Optional. If you leave it empty, the file name is used.">
            {(p) => <input {...p} value={title} maxLength={200} disabled={uploading} placeholder={titleFrom(files) || undefined} onChange={(e) => setTitle(e.target.value)} autoComplete="off" />}
          </Field>
          <Field label="Student label" hint="Optional. Initials or a number are enough.">
            {(p) => <input {...p} value={student} maxLength={200} disabled={uploading} onChange={(e) => setStudent(e.target.value)} autoComplete="off" />}
          </Field>
          <Field label="Assignment question" hint="Optional. Paste it so that repeating the question is not counted as similarity.">
            {(p) => <textarea {...p} value={prompt} maxLength={20000} rows={5} disabled={uploading} onChange={(e) => setPrompt(e.target.value)} />}
          </Field>
          {uploading ? (
            <div role="status">
              <p className="mb-2 font-semibold tabular-nums">{share < 1 ? `Uploading, ${Math.round(share * 100)}%` : "Checking the files"}</p>
              <Progress value={share < 1 ? share : null} label="Upload" />
              <Button className="mt-4" onClick={() => abort.current?.abort()}>
                Cancel upload
              </Button>
            </div>
          ) : (
            <div>
              <Button type="submit" look="primary">
                Upload and read
              </Button>
              <p className="mt-3 max-w-[48ch] text-note text-graphite">Files stay on this Mac. A handwritten page takes about 6 seconds to read.</p>
            </div>
          )}
        </section>
      </form>
    </DropZone>
  );
}

function Page({ file, index, count, disabled, onMove, onRemove }: { file: File; index: number; count: number; disabled: boolean; onMove: (to: number) => void; onRemove: () => void }) {
  const icon = "grid size-10 place-items-center rounded-control text-graphite hover:bg-desk hover:text-ink disabled:text-rule disabled:hover:bg-transparent";
  return (
    <li className="flex items-center gap-3 px-3 py-2.5 sm:px-4">
      <Thumbnail file={file} />
      <div className="min-w-0 flex-1">
        <p className="truncate" title={file.name}>
          {file.name}
        </p>
        <p className="text-note text-graphite">{size(file.size)}</p>
      </div>
      <div className="flex shrink-0">
        <button type="button" className={icon} disabled={disabled || index === 0} aria-label={`Move ${file.name} up`} onClick={() => onMove(index - 1)}>
          <ArrowUp size={18} aria-hidden />
        </button>
        <button type="button" className={icon} disabled={disabled || index === count - 1} aria-label={`Move ${file.name} down`} onClick={() => onMove(index + 1)}>
          <ArrowDown size={18} aria-hidden />
        </button>
        <button type="button" className={icon} disabled={disabled} aria-label={`Remove ${file.name}`} onClick={onRemove}>
          <X size={18} aria-hidden />
        </button>
      </div>
    </li>
  );
}

/** Browsers cannot show HEIC or TIFF, so those and PDFs get a plain sheet. */
function Thumbnail({ file }: { file: File }) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!/\.(jpe?g|png|webp)$/i.test(file.name)) return;
    const made = URL.createObjectURL(file);
    setUrl(made);
    return () => URL.revokeObjectURL(made);
  }, [file]);
  return (
    <span className="grid h-14 w-11 shrink-0 place-items-center overflow-hidden rounded-sheet border border-rule bg-desk/60 text-graphite">
      {url ? <img src={url} alt="" className="size-full object-cover" onError={() => setUrl(null)} /> : <FileText size={20} aria-hidden />}
    </span>
  );
}
