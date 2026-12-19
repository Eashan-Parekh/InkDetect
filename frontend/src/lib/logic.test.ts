import { describe, expect, it } from "vitest";
import type { Assignment } from "./api";
import { groups, home, search } from "./assignments";
import { addFiles, MAX_FILES, move, titleFrom } from "./files";
import { crop } from "./loupe";
import { segment, toUtf16 } from "./segments";

const file = (name: string, size = 10, lastModified = 1) => {
  const f = new File(["x"], name, { lastModified });
  Object.defineProperty(f, "size", { value: size });
  return f;
};

describe("marking passages", () => {
  it("draws overlapping findings and keeps every character", () => {
    const text = "One two three four.\n\nFive six.";
    const out = segment(text, [{ id: "a", start: 4, end: 13 }, { id: "b", start: 8, end: 18 }, { id: "c", start: 21, end: 25 }]);
    expect(out.map((p) => p.map((s) => s.text).join(""))).toEqual(["One two three four.", "Five six."]);
    expect(out[0]!.map((s) => [s.text, s.ids.length])).toEqual([["One ", 0], ["two ", 1], ["three", 2], [" four", 1], [".", 0]]);
    expect(out[1]![0]).toEqual({ text: "Five", ids: ["c"], opens: ["c"] });
  });
  it("numbers a finding once even when it spans paragraphs", () => {
    const out = segment("One two.\n\nThree four.", [{ id: "a", start: 4, end: 15 }]);
    expect(out.flat().flatMap((s) => s.opens)).toEqual(["a"]);
    expect(out.flat().filter((s) => s.ids.includes("a")).map((s) => s.text)).toEqual(["two.", "Three"]);
  });
  it("counts characters the way the server does", () => {
    const text = "Hi \u{1F600} there";
    expect(toUtf16(text)(5)).toBe(6);
    expect(segment(text, [{ id: "a", start: 5, end: 10 }])[0]![1]!.text).toBe("there");
  });
});

describe("assignments", () => {
  const make = (id: string, status: Assignment["status"], title = id, student = "") => ({ id, status, title, student }) as Assignment;
  const all = [make("1", "ready", "Café review", "Student 4"), make("2", "review"), make("3", "analysing"), make("4", "failed")];
  it("puts work for the teacher first and hides empty groups", () => {
    expect(groups(all).map((g) => g.id)).toEqual(["check", "problem", "working", "ready"]);
    expect(groups([all[0]!]).map((g) => g.id)).toEqual(["ready"]);
  });
  it("searches titles and student labels without accents", () => {
    expect(search(all, "cafe 4").map((a) => a.id)).toEqual(["1"]);
    expect(search(all, "  ")).toHaveLength(4);
  });
  it("opens each assignment where the next step is", () => {
    expect(all.map(home)).toEqual(["/a/1/report", "/a/2/text", "/a/3", "/a/4"]);
  });
});

describe("choosing files", () => {
  it("sorts by page number and refuses what cannot be read", () => {
    const { files, refused } = addFiles([], [file("page 10.jpg"), file("page 2.HEIC"), file("notes.docx"), file("big.pdf", 61 * 1024 * 1024), file("empty.png", 0)]);
    expect(files.map((f) => f.name)).toEqual(["page 2.HEIC", "page 10.jpg"]);
    expect(refused.map((r) => r.name)).toEqual(["big.pdf", "empty.png", "notes.docx"]);
  });
  it("refuses repeats and too many files", () => {
    const one = file("a.jpg");
    expect(addFiles([one], [file("a.jpg")]).refused).toHaveLength(1);
    const many = Array.from({ length: MAX_FILES + 1 }, (_, i) => file(`${i}.jpg`));
    expect(addFiles([], many)).toMatchObject({ files: { length: MAX_FILES }, refused: { length: 1 } });
  });
  it("suggests a title only when the name says something", () => {
    expect(titleFrom([file("Volcano_report-final.pdf")])).toBe("Volcano report final");
    for (const name of ["IMG_2041.HEIC", "20261218 0930.jpg", "scan.pdf", "DSC-0001 (2).jpg"]) expect(titleFrom([file(name)])).toBe("");
  });
  it("moves pages within bounds", () => {
    expect(move([1, 2, 3], 2, 0)).toEqual([3, 1, 2]);
    expect(move([1, 2, 3], 0, 9)).toEqual([2, 3, 1]);
  });
});

describe("magnifying a word", () => {
  const page = { width: 1000, height: 1400 };
  const view = { width: 600, height: 120 };
  it("centres the word and fits it in the window", () => {
    const c = crop([0.4, 0.5, 0.5, 0.52], page, view);
    expect(c.word.left + c.word.width / 2).toBeCloseTo(300);
    expect(c.word.top + c.word.height / 2).toBeCloseTo(60);
    expect(c.word.height).toBeLessThanOrEqual(61);
  });
  it("never shows space beyond the page edge", () => {
    const c = crop([0.0, 0.0, 0.1, 0.02], page, view);
    expect(c.x).toBe(0);
    expect(c.y).toBe(0);
  });
});
