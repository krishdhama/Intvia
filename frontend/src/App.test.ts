import { describe, expect, it } from "vitest";
import { ROUTES } from "./App";
import { match } from "./lib/router";

describe("routes", () => {
  it("cover every page in SITEMAP §2", () => {
    expect(ROUTES.map(([p]) => p)).toEqual(
      expect.arrayContaining([
        "/",
        "/setup",
        "/consent",
        "/check",
        "/preparing/:id",
        "/interview/:id",
        "/report/:id",
        "/privacy",
        "/about",
      ]),
    );
  });

  it("match() extracts params and rejects other paths", () => {
    expect(match("/report/:id", "/report/abc-123")).toEqual({ id: "abc-123" });
    expect(match("/report/:id", "/report/a%20b")).toEqual({ id: "a b" });
    expect(match("/report/:id", "/report")).toBeNull();
    expect(match("/setup", "/consent")).toBeNull();
    expect(match("/", "/")).toEqual({});
  });
});
