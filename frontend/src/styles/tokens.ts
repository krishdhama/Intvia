/** The colour tokens from index.css, for the contrast test and inline SVG. Keep in sync. */
export const tokens = {
  brand: "#1e4636",
  primary: "#2447d6",
  primarySoft: "#f3f6ff",
  page: "#eef2ef",
  surface: "#ffffff",
  line: "#dde3df",
  ink: "#1b2420",
  muted: "#5b6660",
  success: "#2e6f3e",
  successSoft: "#e5f0e4",
  danger: "#b83232",
  dangerSoft: "#fbeaea",
  warn: "#8a5a00",
  warnSoft: "#fdf4e3",
} as const;

export type Token = keyof typeof tokens;

/** Text-on-background pairs the UI actually uses; each must reach WCAG AA (4.5:1). */
export const textPairs: [Token, Token][] = [
  ["ink", "surface"],
  ["ink", "page"],
  ["muted", "surface"],
  ["muted", "page"],
  ["brand", "surface"],
  ["brand", "page"],
  ["primary", "surface"],
  ["primary", "primarySoft"],
  ["surface", "primary"],
  ["surface", "brand"],
  ["surface", "danger"],
  ["surface", "success"],
  ["success", "successSoft"],
  ["danger", "dangerSoft"],
  ["warn", "warnSoft"],
  ["ink", "successSoft"],
];

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function luminance(hex: string): number {
  const n = Number.parseInt(hex.slice(1), 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [
    number,
    number,
  ];
  return (hi + 0.05) / (lo + 0.05);
}
