import { describe, expect, it } from "vitest";
import {
  MAX_RESUME_BYTES,
  canContinue,
  jdRemaining,
  resumeError,
} from "./validate";

const pdf = { name: "cv.PDF", size: 1000, type: "" };
const docx = { name: "cv.docx", size: 1000, type: "" };

describe("setup validation", () => {
  it("accepts PDF and DOCX by name or type, rejects others and oversize files", () => {
    expect(resumeError(pdf)).toBeNull();
    expect(resumeError(docx)).toBeNull();
    expect(
      resumeError({ name: "cv", size: 10, type: "application/pdf" }),
    ).toBeNull();
    expect(resumeError({ name: "cv.png", size: 10, type: "image/png" })).toBe(
      "type",
    );
    expect(resumeError({ ...pdf, size: MAX_RESUME_BYTES + 1 })).toBe("size");
  });

  it("counts JD characters still needed, ignoring outer whitespace", () => {
    expect(jdRemaining("")).toBe(200);
    expect(jdRemaining(`  ${"x".repeat(150)}  `)).toBe(50);
    expect(jdRemaining("x".repeat(250))).toBe(0);
  });

  it("needs a valid resume, a long enough JD and a chosen level (no default, FR-04)", () => {
    const jd = "x".repeat(200);
    expect(canContinue(pdf, jd, "sde1")).toBe(true);
    expect(canContinue(null, jd, "sde1")).toBe(false);
    expect(canContinue(pdf, jd, null)).toBe(false);
    expect(canContinue(pdf, "short", "intern")).toBe(false);
    expect(canContinue({ ...pdf, name: "a.txt" }, jd, "sde2")).toBe(false);
  });
});
