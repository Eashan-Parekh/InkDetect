export type AIState = "INSUFFICIENT_EVIDENCE" | "NO_STRONG_INDICATORS" | "INCONCLUSIVE" | "INDICATORS_PRESENT";
export type Status = "reading" | "review" | "analysing" | "ready" | "failed";
export type Box = [number, number, number, number];

export interface Job {
  id: string;
  kind: "read" | "analyse";
  status: "queued" | "running" | "done" | "failed" | "cancelled";
  stage: string;
  progress: number;
  error: string | null;
  ahead: number;
  started_at: number;
}

export interface Assignment {
  id: string;
  title: string;
  student: string;
  prompt: string;
  status: Status;
  created_at: number;
  updated_at: number;
  pages: number;
  failed_pages: number;
  originals_due_at: number | null;
  originals_deleted_at: number | null;
  transcript_version: number;
  confirmed: boolean;
  job: Job | null;
  report: { state: AIState; label: string; created_at: number; stale: boolean; matches: number } | null;
}

export interface ReadWord {
  t: string;
  b: Box | null;
  row: number;
  para: boolean;
  line: boolean;
  src: "both" | "first" | "second" | "embedded";
  alt: string | null;
  u: boolean;
  risk: number;
}

export interface Quality {
  words: number;
  uncertain: number;
  uncertain_share: number;
  expected_wrong_share: number;
  from_second: number;
  sharpness: number | null;
  readers: string;
  note: string | null;
}

export interface Page {
  id: string;
  position: number;
  method: "pending" | "pdf-text" | "ocr" | "typed" | "failed";
  error: string | null;
  text: string;
  edited: boolean;
  width: number | null;
  height: number | null;
  has_image: boolean;
  reading: { words: ReadWord[]; missing?: { t: string; b: Box; after: number }[]; quality: Quality } | null;
  checked: number[];
}

export interface AssignmentDetail extends Assignment {
  files: { display_name: string; kind: string; bytes: number }[];
  page_list: Page[];
}

export interface Match {
  type: "exact" | "near" | "meaning";
  start: number;
  end: number;
  source_id: string;
  source_title: string;
  source_kind: "reference" | "assignment";
  excerpt: string;
  source_excerpt: string;
  words: number;
  score: number;
  discounted: string | null;
}

export interface NewerAI {
  n: number;
  found: number;
  ci: [number, number];
}

export interface Technical {
  score: number;
  threshold: number;
  mixed_from: number;
  sections: number;
  tested_length: number; tested_wrong_words: number;
  false_positive_rate: number;
  false_positive_interval: [number, number];
  catch_rate: number | null;
  catch_interval: [number, number] | null;
  /** A separate, small test with essays by a newer AI model. */
  newer_ai?: NewerAI | null;
  detector: string;
  calibration: string;
}

export interface WritingItem {
  id: string;
  name: string;
  value: string;
  detail: string;
  explanation: string;
  innocent: string;
  histogram?: { label: string; count: number }[];
  phrases?: { phrase: string; count: number; spans: [number, number][] }[];
  sections?: { name: string; start: number; end: number; words: number; sentence_length: number; variety: number; word_length: number }[];
}

export interface Report {
  assignment: Assignment;
  created_at: number;
  stale: boolean;
  text: string;
  versions: Record<string, string | null>;
  ai: { state: AIState; label: string; headline: string; reasons: { code: string; text: string }[]; limited: boolean; technical: Technical | null };
  similarity: {
    error?: string;
    note?: string;
    removed_sources?: number;
    matches: Match[];
    searched: { reference: number; assignment: number; internet: boolean };
    matched_words: number;
    total_words: number;
  };
  writing: { error?: string; words?: number; sentences?: number; paragraphs?: number; items: WritingItem[]; hidden: { name: string; reason: string }[] };
  transcription: {
    method: "ocr" | "typed" | "embedded";
    confirmed: boolean;
    words_read: number;
    uncertain: number;
    /** Marked words that were never checked. */
    unchecked: number;
    /** Places where words may be missing that nobody dealt with. */
    gaps?: number;
    expected_wrong_share: number;
    failed_pages: number;
    edited: boolean;
    pages: { position: number; method: Page["method"]; error: string | null; edited: boolean; quality: Quality | null }[];
  };
  accuracy: Accuracy;
  /** Sentences shared with the PDF. */
  said: { overall: string; review: string; ai_notes: string[]; transcription: string; similarity: string; searched: string; writing: string; limitations: string[]; next_steps: string[] };
}

export interface Accuracy {
  handwriting_cer?: number;
  handwriting_target?: number;
  handwriting_target_met?: boolean;
  handwriting_wrong_words?: number;
  handwriting_note?: string;
  words_left_out?: number;
  errors_marked?: number;
  correct_marked?: number;
  pages_tested?: number;
}

export interface Source {
  id: string;
  title: string;
  words: number;
  created_at: number;
  preview: string;
}

/** How the detector did for one text length and reading quality. */
export interface DetectorLevel {
  max_wrong: number;
  passed: boolean;
  limited: boolean;
  fpr: number;
  fpr_ci: [number, number];
  tpr: number | null;
  tpr_ci: [number, number] | null;
}

export interface Settings {
  retention_days: number;
  storage: { originals: number; database: number; models: number };
  folder: string;
  version: string;
  accuracy: Accuracy;
  detector: { enabled: boolean; name: string; lengths: { words: number; levels: DetectorLevel[] }[]; newer_ai?: NewerAI | null };
  models: { name: string; purpose: string; license: string; installed: boolean; bytes: number }[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const OFFLINE = "InkDetect is not responding. Check that it is still running in the Terminal window, then try again.";

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const form = body instanceof FormData;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { "X-InkDetect": "1", ...(body !== undefined && !form ? { "Content-Type": "application/json" } : {}) },
      ...(body === undefined ? {} : { body: form ? body : JSON.stringify(body) }),
    });
  } catch {
    throw new ApiError(OFFLINE, 0);
  }
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = (data as { error?: unknown } | null)?.error;
    throw new ApiError(typeof message === "string" ? message : "Something went wrong. Try again.", response.status);
  }
  return data as T;
}

/** Uploads use XMLHttpRequest because fetch cannot report upload progress. */
function send<T>(path: string, form: FormData, onProgress: (share: number) => void, signal?: AbortSignal): Promise<T> {
  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", `/api${path}`);
    request.setRequestHeader("X-InkDetect", "1");
    request.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    request.onerror = () => reject(new ApiError(OFFLINE, 0));
    request.onabort = () => reject(new ApiError("Upload cancelled.", 0));
    request.onload = () => {
      let data: unknown = null;
      try {
        data = JSON.parse(request.responseText);
      } catch {
        /* handled below */
      }
      if (request.status >= 200 && request.status < 300) resolve(data as T);
      else reject(new ApiError((data as { error?: string } | null)?.error ?? "The upload did not finish. Try again.", request.status));
    };
    signal?.addEventListener("abort", () => request.abort());
    request.send(form);
  });
}

const one = (id: string) => `/assignments/${encodeURIComponent(id)}`;

export const api = {
  health: () => call<{ ok: boolean; worker: boolean; working: number; detector_enabled: boolean }>("GET", "/health"),
  assignments: () => call<{ assignments: Assignment[] }>("GET", "/assignments").then((r) => r.assignments),
  assignment: (id: string) => call<AssignmentDetail>("GET", one(id)),
  create: (files: File[], details: { title: string; student: string; prompt: string }, onProgress: (share: number) => void, signal?: AbortSignal) => {
    const form = new FormData();
    for (const file of files) form.append("files", file, file.name);
    for (const [key, value] of Object.entries(details)) form.append(key, value);
    return send<Assignment>("/assignments", form, onProgress, signal);
  },
  update: (id: string, details: { title?: string; student?: string; prompt?: string }) => call<Assignment>("PATCH", one(id), details),
  remove: (id: string) => call<{ deleted: true }>("DELETE", one(id)),
  removeOriginals: (id: string) => call<Assignment>("DELETE", `${one(id)}/originals`),
  saveText: (id: string, page: string, text: string, version: number) => call<{ version: number }>("PUT", `${one(id)}/pages/${page}/text`, { text, version }),
  saveChecked: (id: string, page: string, words: number[]) => call<{ checked: number }>("PUT", `${one(id)}/pages/${page}/checked`, { words }),
  reorder: (id: string, pages: string[]) => call<{ version: number }>("PUT", `${one(id)}/order`, { pages }),
  removePage: (id: string, page: string) => call<{ version: number }>("DELETE", `${one(id)}/pages/${page}`),
  confirm: (id: string, version: number) => call<{ queued: true }>("POST", `${one(id)}/confirm`, { version }),
  analyse: (id: string) => call<{ queued: true }>("POST", `${one(id)}/analyse`),
  retry: (id: string) => call<{ queued: true }>("POST", `${one(id)}/retry`),
  cancel: (id: string) => call<{ cancelled: true }>("POST", `${one(id)}/cancel`),
  report: (id: string) => call<Report>("GET", `${one(id)}/report`),
  reportPdf: (id: string) => `/api${one(id)}/report.pdf`,
  image: (id: string, page: string) => `/api${one(id)}/pages/${page}/image`,
  sources: () => call<{ sources: Source[] }>("GET", "/sources").then((r) => r.sources),
  addSource: (title: string, text: string) => call<Source>("POST", "/sources", { title, text }),
  addSourceFile: (file: File) => {
    const form = new FormData();
    form.append("file", file, file.name);
    return call<Source>("POST", "/sources/file", form);
  },
  removeSource: (id: string) => call<{ deleted: true }>("DELETE", `/sources/${encodeURIComponent(id)}`),
  settings: () => call<Settings>("GET", "/settings"),
  saveSettings: (retention_days: number) => call<Settings>("PUT", "/settings", { retention_days }),
};
