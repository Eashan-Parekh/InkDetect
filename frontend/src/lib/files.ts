const MB = 1024 * 1024;
export const ACCEPT = ".jpg,.jpeg,.png,.heic,.heif,.webp,.tif,.tiff,.pdf";
export const MAX_FILES = 40;
const MAX_FILE = 60 * MB;
const MAX_TOTAL = 400 * MB;

export interface Refused {
  name: string;
  why: string;
}

const order = new Intl.Collator("en", { numeric: true, sensitivity: "base" });

/** Catch obvious problems before uploading. The server checks the contents again. */
export function addFiles(current: readonly File[], added: readonly File[]): { files: File[]; refused: Refused[] } {
  const files = [...current];
  const refused: Refused[] = [];
  let total = files.reduce((n, f) => n + f.size, 0);
  // Phone photos arrive in any order; names usually carry the page order.
  for (const file of [...added].sort((a, b) => order.compare(a.name, b.name))) {
    const refuse = (why: string) => refused.push({ name: file.name, why });
    if (!new RegExp(`(${ACCEPT.replaceAll(".", "\\.").replaceAll(",", "|")})$`, "i").test(file.name)) refuse("This type of file cannot be read. Use a photo or a PDF.");
    else if (!file.size) refuse("This file is empty.");
    else if (file.size > MAX_FILE) refuse("This file is larger than 60 MB.");
    else if (files.some((f) => f.name === file.name && f.size === file.size && f.lastModified === file.lastModified)) refuse("This file is already in the list.");
    else if (files.length >= MAX_FILES) refuse(`An assignment can have up to ${MAX_FILES} files.`);
    else if (total + file.size > MAX_TOTAL) refuse("Together, the files are larger than 400 MB.");
    else {
      files.push(file);
      total += file.size;
    }
  }
  return { files, refused };
}

export function move<T>(items: readonly T[], from: number, to: number): T[] {
  const out = [...items];
  const [item] = out.splice(from, 1);
  if (item !== undefined) out.splice(Math.max(0, Math.min(to, out.length)), 0, item);
  return out;
}

/** A starting title from the first file's name, unless it is only a camera number. */
export function titleFrom(files: readonly File[]): string {
  const name = (files[0]?.name ?? "").replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
  return /^(img|dsc|dscf|pxl|scan|image|photo|screenshot)?\s*[\d\s().:]*$/i.test(name) ? "" : name.slice(0, 200);
}
