import { test, expect } from "vitest";
import { duration, name } from "./display";
test("long durations and unicode paths", () => {
  expect(duration(3661.9)).toBe("01:01:01");
  expect(name("D:\\Folder\\é 1.mp4")).toBe("é 1.mp4");
});
