import { describe, expect, it } from "vitest";
import type { Page, ReadWord } from "./api";
import { place, wordAt } from "./place";
import { insertAt, missingId, nextOpen, stopsOn } from "./stops";

const w = (t: string, u = false, more: Partial<ReadWord> = {}): ReadWord => ({ t, b: [0, 0, 0.1, 0.1], row: 0, para: false, line: false, src: "both", alt: null, u, risk: 0, ...more });
const page = (words: ReadWord[], missing?: { t: string; b: [number, number, number, number]; after: number }[]) => ({ reading: { words, missing, quality: {} } }) as unknown as Page;

describe("stops", () => {
  const p = page([w("The"), w("dag", true), w("ran", false, { alt: "run" }), w("hom", true)], [{ t: "very fast", b: [0, 0, 1, 1], after: 2 }]);
  const text = "The dag ran hom";

  it("lists marked words, differing words and gaps in reading order", () => {
    const stops = stopsOn(p, 0, { text, checked: new Set() });
    expect(stops.map((s) => [s.word?.text ?? "gap", s.open])).toEqual([["dag", true], ["ran", false], ["gap", true], ["hom", true]]);
    expect(stops[2]!.at).toBe(text.indexOf("ran") + 3);
  });

  it("closes a word once it is changed or checked", () => {
    const open = (t: string, checked: number[]) => stopsOn(p, 0, { text: t, checked: new Set(checked) }).filter((s) => s.open).map((s) => s.word?.text ?? "gap");
    expect(open("The dog ran hom", [])).toEqual(["gap", "hom"]);
    expect(open(text, [1, missingId(p, 0)])).toEqual(["hom"]);
  });

  it("steps forwards and backwards, and round to the start", () => {
    const stops = stopsOn(p, 0, { text, checked: new Set() });
    expect(nextOpen(stops, null)?.word?.text).toBe("dag");
    expect(nextOpen(stops, { page: 0, at: 4 })?.missing).toBe(0);
    expect(nextOpen(stops, { page: 0, at: 12 })?.word?.text).toBe("dag");
    expect(nextOpen(stops, { page: 0, at: 4 }, -1)?.word?.text).toBe("hom");
    expect(nextOpen([], null)).toBeNull();
  });

  it("adds missing words with single spaces", () => {
    expect(insertAt("The dog ran home", 11, "very fast")).toBe("The dog ran very fast home");
    expect(insertAt("home", 0, "go ")).toBe("go home");
    expect(insertAt("", 0, "go")).toBe("go");
  });
});

describe("place", () => {
  it("uses the gap between neighbours when a word has no position", () => {
    const words = [w("a", false, { b: [0.1, 0.2, 0.2, 0.25] }), w("b", false, { b: null }), w("c", false, { b: [0.4, 0.21, 0.5, 0.26] })];
    expect(place(words, 1)).toEqual({ box: [0.2, 0.2, 0.4, 0.26], exact: false });
    expect(place(words, 0)?.exact).toBe(true);
    expect(place(words.slice(1), 0)?.box[2]).toBe(0.5); // covers its only neighbour
    expect(place([w("x", false, { b: null })], 0)).toBeNull();
  });

  it("finds the word under a click, or a close one", () => {
    const words = [w("a", false, { b: [0.1, 0.2, 0.2, 0.25] }), w("c", false, { b: [0.4, 0.2, 0.5, 0.25] })];
    expect(wordAt(words, 0.45, 0.22)).toBe(1);
    expect(wordAt(words, 0.21, 0.22)).toBe(0);
    expect(wordAt(words, 0.8, 0.8)).toBeNull();
  });
});
