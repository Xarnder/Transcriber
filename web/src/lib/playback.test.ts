import { test, expect } from "vitest";
import { cue, groupWords, activeAt } from "./playback";
test("lead-in clamps to zero and supports exact seeking", () => {
  expect(cue(0.1, 0.25)).toBe(0);
  expect(cue(4.25, 0.25)).toBe(4);
  expect(cue(4.25, 0)).toBe(4.25);
});
test("timestamps select only the speaking word and preserve adjacent segments", () => {
  const words = [
    { text: "one", start: 0.25, end: 0.5 },
    { text: "two", start: 0.5, end: 0.65 },
    { text: "three", start: 1, end: 2 },
  ];
  const groups = groupWords(
    [
      { text: "one", start: 0.25, end: 0.5 },
      { text: "two three", start: 0.5, end: 2 },
    ],
    words,
  );
  expect(groups.map((g) => g.items.length)).toEqual([1, 2]);
  expect(
    [0, 0.25, 0.49, 0.5, 0.65, 0.95, 1, 2].map((t) => activeAt(words, t)),
  ).toEqual([-1, 0, 0, 1, -1, -1, 2, -1]);
  expect(groupWords(words, [])[0].items).toEqual([]);
});
