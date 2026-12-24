/**
 * Setup data between /setup, /consent and /check (TDD §6.1). The resume File lives in memory
 * only; the JD and level are mirrored to sessionStorage so a refresh keeps them (SITEMAP §3).
 */
import type { Level } from "../api/types";

export const openingDraft = new Map<string, string>();
const KEY = "intvia.setup";
let consent = false;
export const acceptSetup = () => {
  consent = true;
};
export const setupAccepted = () => consent;
let resume: File | null = null;

export interface SetupData {
  jd: string;
  level: Level | null;
}

export function loadSetup(): SetupData {
  try {
    return {
      jd: "",
      level: null,
      ...(JSON.parse(
        sessionStorage.getItem(KEY) ?? "{}",
      ) as Partial<SetupData>),
    };
  } catch {
    return { jd: "", level: null };
  }
}

export function saveSetup(data: SetupData, file: File | null): void {
  consent = false;
  sessionStorage.setItem(KEY, JSON.stringify(data));
  resume = file;
}

export const setupResume = (): File | null => resume;
export const hasSetup = (): boolean =>
  resume !== null && loadSetup().level !== null;
