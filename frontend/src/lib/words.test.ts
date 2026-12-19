import { describe, expect, it } from "vitest";
import type { ReadWord } from "./api";
import { matchWords, needsCheck, pieces, replaceWord } from "./words";

const read = (text: string, uncertain: string[] = []): ReadWord[] =>
  text.split(/\s+/).filter(Boolean).map((t) => ({ t, b: [0, 0, 1, 1], row: 0, para: false, line: false, src: "both", alt: null, u: uncertain.includes(t), risk: 0 }));
const links = (text: string, original: string) => matchWords(text, read(original)).map((w) => w.read);

describe("matchWords", () => {
  it("pairs unchanged text one to one", () => expect(links("the cat sat\n\non it", "the cat sat on it")).toEqual([0, 1, 2, 3, 4]));
  it("keeps the place of a corrected word", () => expect(links("the dog sat", "the cat sat")).toEqual([0, 1, 2]));
  it("handles added and removed words", () => {
    expect(links("the big cat sat", "the cat sat")).toEqual([0, null, 1, 2]);
    expect(links("the sat", "the cat sat")).toEqual([0, 2]);
  });
  it("keeps later words aligned after several edits", () => expect(links("A one two X three four five six Y", "one two three four five six")).toEqual([null, 0, 1, null, 2, 3, 4, 5, null]));
  it("handles empty text and empty readings", () => {
    expect(matchWords("", read("a b"))).toEqual([]);
    expect(links("typed by hand", "")).toEqual([null, null, null]);
  });
  it("is fast on a long, heavily edited page", () => {
    const original = Array.from({ length: 1500 }, (_, i) => `w${i % 97}`).join(" ");
    const edited = original.replace(/w5\b/g, "x y");
    const start = performance.now();
    expect(matchWords(edited, read(original)).length).toBeGreaterThan(1500);
    expect(performance.now() - start).toBeLessThan(400);
  });
});

describe("pieces", () => {
  it("puts the text back together exactly", () => {
    const text = "  One two\n\nthree.  ";
    expect(pieces(text, matchWords(text, [])).map((p) => p.gap + (p.word?.text ?? "")).join("")).toBe(text);
  });
});

describe("replaceWord", () => {
  const at = (text: string, i: number) => matchWords(text, [])[i]!;
  it("changes only that word", () => expect(replaceWord("a b a", at("a b a", 2), "c")).toBe("a b c"));
  it("allows two words in place of one", () => expect(replaceWord("alot of", at("alot of", 0), " a  lot ")).toBe("a lot of"));
  it("removes a word without leaving a double space", () => {
    expect(replaceWord("a b c", at("a b c", 1), "")).toBe("a c");
    expect(replaceWord("a b", at("a b", 1), "")).toBe("a");
  });
});

describe("needsCheck", () => {
  it("clears once the word is changed or checked", () => {
    const original = read("the hause is", ["hause"]);
    const check = (text: string, done: number[] = []) => matchWords(text, original).map((w) => needsCheck(w, original, new Set(done)));
    expect(check("the hause is")).toEqual([false, true, false]);
    expect(check("the house is")).toEqual([false, false, false]);
    expect(check("the hause is", [1])).toEqual([false, false, false]);
  });
});
