import { test, expect } from "vitest";
import { captions, clampOffset, subtitleAt } from "./subtitles";

const items = [
  { text: "first", start: 1, end: 1.5 },
  { text: "second", start: 1.5, end: 2 },
];
const cues = captions([{ text: "first second", start: 1, end: 2, items }]);

test("delay and advance captions and word highlights against media time", () => {
  expect(subtitleAt(cues, 1, 100).caption).toBeUndefined();
  expect(subtitleAt(cues, 1.1, 100).word?.text).toBe("first");
  expect(subtitleAt(cues, 1.4, -100).word?.text).toBe("second");
  expect(subtitleAt(cues, 2.1, 100).caption).toBeUndefined();
  expect(subtitleAt(cues, 0.9, -100).word?.text).toBe("first");
  expect(subtitleAt([], 1, 0).caption).toBeUndefined();
});
test("fall back to segment timing without word data", () => {
  const fallback = captions([{ start: 2, end: 3, text: "example", items: [] }]);
  expect(subtitleAt(fallback, 2, 0).caption?.text).toBe("example");
  expect(subtitleAt(fallback, 3, 0).caption).toBeUndefined();
});
test("long captions split on actual word boundaries without dropping words", () => {
  const many = Array.from({ length: 24 }, (_, i) => ({
    text: "speech",
    start: i / 5,
    end: (i + 1) / 5,
  }));
  const parts = captions([
    {
      text: many.map((w) => w.text).join(" "),
      start: 0,
      end: 4.8,
      items: many,
    },
  ]);
  expect(parts.length).toBeGreaterThan(1);
  expect(parts.flatMap((p) => p.items)).toEqual(many);
  for (const p of parts) {
    expect(p.start).toBe(p.items[0].start);
    expect(p.end).toBe(p.items[p.items.length - 1].end);
  }
  expect(
    captions([
      {
        text: "你好",
        start: 1,
        end: 2,
        items: [
          { ...items[0], text: "你" },
          { ...items[1], text: "好" },
        ],
      },
    ])[0].text,
  ).toBe("你好");
});
test("invalid and out-of-range offsets are bounded", () => {
  expect(clampOffset(NaN)).toBe(0);
  expect(clampOffset(-700000)).toBe(-600000);
  expect(clampOffset(700000)).toBe(600000);
  expect(clampOffset(199.99)).toBe(200);
});
