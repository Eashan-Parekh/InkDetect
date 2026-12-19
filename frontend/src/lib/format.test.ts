import { describe, expect, it } from "vitest";
import { imagesLeft, plural, size, until, when } from "./format";

const now = new Date(2026, 11, 18, 15, 0).getTime();
const at = (d: number, h = 9) => new Date(2026, 11, d, h).getTime() / 1000;

it("names recent days", () => {
  expect(when(at(18), now)).toBe("Today at 9:00 AM");
  expect(when(at(17, 23), now)).toBe("Yesterday at 11:00 PM");
  expect(when(at(3), now)).toBe("December 3");
  expect(when(new Date(2025, 5, 1).getTime() / 1000, now)).toBe("June 1, 2025");
});
it("counts days until a date", () => {
  expect(until(at(18, 23), now)).toBe("today");
  expect(until(at(19, 1), now)).toBe("tomorrow");
  expect(until(at(25), now)).toBe("in 7 days");
});
it("writes sizes and counts", () => {
  expect([size(0), size(1500), size(2_400_000), size(3_100_000_000)]).toEqual(["0 bytes", "2 KB", "2.4 MB", "3.1 GB"]);
  expect([plural(1, "page"), plural(2, "page"), plural(1200, "word")]).toEqual(["1 page", "2 pages", "1,200 words"]);
});

describe("imagesLeft", () => {
  const now = new Date(2026, 11, 18, 15).getTime();
  const at = (days: number) => ({ originals_due_at: new Date(2026, 11, 18 + days, 9).getTime() / 1000, originals_deleted_at: null });
  it("says how long the images stay", () => {
    expect(imagesLeft(at(7), now)).toBe("Images kept 7 more days");
    expect(imagesLeft(at(1), now)).toBe("Images kept 1 more day");
    expect(imagesLeft(at(0), now)).toBe("Images go today");
    expect(imagesLeft({ originals_due_at: null, originals_deleted_at: null }, now)).toBe("Images kept");
    expect(imagesLeft({ originals_due_at: 1, originals_deleted_at: 2 }, now)).toBe("Images deleted");
  });
});
