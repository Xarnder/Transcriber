export type TimedText = { text: string; start: number; end: number };
export function activeAt(items: TimedText[], seconds: number) {
  let lo = 0,
    hi = items.length;
  while (lo < hi) {
    const mid = Math.floor((lo + hi) / 2);
    if (items[mid].start <= seconds) lo = mid + 1;
    else hi = mid;
  }
  return lo > 0 && seconds < items[lo - 1].end ? lo - 1 : -1;
}
export function groupWords(segments: TimedText[], words: TimedText[]) {
  let next = 0;
  return segments.map((s) => {
    const first = next;
    while (next < words.length && words[next].start < s.end) next++;
    return { ...s, items: words.slice(first, next) };
  });
}
export function cue(start: number, lead: number) {
  return Math.max(0, start - lead);
}

export type PlaylistEntry = {
  id: number;
  rel: string;
  position: number | null;
  status: string;
};

export function playbackOrder(a: PlaylistEntry, b: PlaylistEntry) {
  const last = Number.MAX_SAFE_INTEGER;
  const filename = (path: string) => path.split("\\").pop() ?? path;
  return (
    (a.position ?? last) - (b.position ?? last) ||
    filename(a.rel).localeCompare(filename(b.rel), undefined, {
      numeric: true,
    }) ||
    a.rel.localeCompare(b.rel) ||
    a.id - b.id
  );
}

export function moveVideo<T>(items: T[], from: number, to: number) {
  if (
    from === to ||
    from < 0 ||
    to < 0 ||
    from >= items.length ||
    to >= items.length
  )
    return items;
  const next = [...items];
  const [item] = next.splice(from, 1);
  next.splice(to, 0, item);
  return next;
}
