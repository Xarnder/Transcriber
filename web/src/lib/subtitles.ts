import { activeAt, type TimedText } from "./playback";

export type Caption = TimedText & { items: TimedText[]; compact: boolean };

// Keep short, readable phrases. Split only at real word boundaries.
export function captions(
  groups: (TimedText & { items: TimedText[] })[],
): Caption[] {
  const result: Caption[] = [];
  for (const group of groups) {
    if (!group.items.length) {
      if (group.text && group.end > group.start)
        result.push({ ...group, compact: false });
      continue;
    }
    const compact = !group.text.includes(" ") && group.items.length > 1;
    const limit = compact ? 30 : 68;
    let items: TimedText[] = [];
    let length = 0;
    function flush() {
      if (!items.length) return;
      result.push({
        items,
        compact,
        start: items[0].start,
        end: items[items.length - 1].end,
        text: items.map((w) => w.text).join(compact ? "" : " "),
      });
      items = [];
      length = 0;
    }
    for (const w of group.items) {
      if (items.length && length + w.text.length > limit) flush();
      items.push(w);
      length += w.text.length + (compact ? 0 : 1);
    }
    flush();
  }
  return result;
}

// Integer milliseconds avoid accumulating rounding errors on repeated nudges.
export function clampOffset(ms: number) {
  return Number.isFinite(ms)
    ? Math.max(-600000, Math.min(600000, Math.round(ms)))
    : 0;
}

export function subtitleAt(cues: Caption[], position: number, delayMs: number) {
  const time = (Math.round(position * 1000000) - delayMs * 1000) / 1000000;
  const caption = cues[activeAt(cues, time)];
  return { caption, word: caption?.items[activeAt(caption.items, time)] };
}
