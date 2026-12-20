/** Client-side setup checks (FR-02-FR-04); the server re-validates by magic bytes. */
import type { Level } from "../api/types";

export const MAX_RESUME_BYTES = 5 * 1024 * 1024;
export const MIN_JD_CHARS = 200;

export const LEVELS: { id: Level; label: string; description: string }[] = [
  // Descriptions from levels.yaml (the PNG's card copy is placeholder).
  {
    id: "intern",
    label: "Intern",
    description:
      "Students with no full-time experience: CS fundamentals and your projects.",
  },
  {
    id: "sde1",
    label: "SDE-1",
    description:
      "0–2 years: fundamentals applied to your stack, debugging, testing, API and schema design.",
  },
  {
    id: "sde2",
    label: "SDE-2",
    description:
      "2–5 years: ownership, trade-offs, scaling, production incidents and component design.",
  },
];

export type ResumeError = "type" | "size" | null;

export function resumeError(file: {
  name: string;
  size: number;
  type: string;
}): ResumeError {
  const name = file.name.toLowerCase();
  const pdf = name.endsWith(".pdf") || file.type === "application/pdf";
  const docx =
    name.endsWith(".docx") ||
    file.type ===
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
  if (!pdf && !docx) return "type";
  return file.size > MAX_RESUME_BYTES ? "size" : null;
}

export function jdRemaining(jd: string): number {
  return Math.max(0, MIN_JD_CHARS - jd.trim().length);
}

export function canContinue(
  resume: { name: string; size: number; type: string } | null,
  jd: string,
  level: Level | null,
): boolean {
  return (
    resume !== null &&
    resumeError(resume) === null &&
    jdRemaining(jd) === 0 &&
    level !== null
  );
}
