export function duration(s: number) {
  if (!Number.isFinite(s)) return "—";
  s = Math.floor(s);
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60]
    .map((x) => String(x).padStart(2, "0"))
    .join(":");
}
export function name(path: string) {
  return path.split("\\").pop() || "";
}
