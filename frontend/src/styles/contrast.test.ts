// @ts-expect-error -- Node built-in, always present under vitest; no @types/node dependency.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { contrast, textPairs, tokens } from "./tokens";

const css: string = readFileSync(
  new URL("../index.css", import.meta.url),
  "utf8",
);

describe("design tokens", () => {
  it.each(textPairs)("%s on %s meets WCAG AA (4.5:1)", (fg, bg) => {
    expect(contrast(tokens[fg], tokens[bg])).toBeGreaterThanOrEqual(4.5);
  });

  it("contrast() matches known values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#ffffff", "#ffffff")).toBeCloseTo(1, 5);
  });

  it("tokens.ts matches the CSS theme", () => {
    for (const hex of Object.values(tokens)) expect(css).toContain(hex);
  });
});
