import { describe, expect, it, vi } from "vitest";
import { ApiError, Client } from "./client";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status });

describe("api client", () => {
  it("returns bodies and maps the error envelope", async () => {
    const fetchFn = vi
      .fn()
      .mockResolvedValueOnce(json(200, { status: "ok", quota_remaining: 9000 }))
      .mockResolvedValueOnce(
        json(429, { error: { code: "quota_exhausted", message: "used up" } }),
      );
    const c = new Client("/api", fetchFn);
    expect(await c.health()).toEqual({ status: "ok", quota_remaining: 9000 });
    await expect(c.health()).rejects.toMatchObject({
      code: "quota_exhausted",
      status: 429,
    });
    expect(fetchFn).toHaveBeenCalledWith("/api/health", {});
  });

  it("retries events 3 times on network errors with backoff, then gives up", async () => {
    const sleeps: number[] = [];
    const fetchFn = vi.fn().mockRejectedValue(new TypeError("offline"));
    const c = new Client("/api", fetchFn, async (ms) => void sleeps.push(ms));
    await expect(
      c.sendEvent("s", { type: "control", action: "repeat" }),
    ).rejects.toBeInstanceOf(ApiError);
    expect(fetchFn).toHaveBeenCalledTimes(4);
    expect(sleeps).toEqual([500, 1000, 2000]);
  });

  it("does not retry non-event calls; 202 report is null; 204 delete", async () => {
    const fetchFn = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("offline"))
      .mockResolvedValueOnce(json(202, { status: "reporting" }))
      .mockResolvedValueOnce(new Response(null, { status: 204 }))
      .mockResolvedValueOnce(new Response("not json", { status: 500 }));
    const c = new Client("/api", fetchFn, async () => {});
    await expect(c.status("s")).rejects.toMatchObject({
      code: "network_error",
    });
    expect(await c.report("s")).toBeNull();
    await expect(c.remove("s")).resolves.toBeUndefined();
    await expect(c.health()).rejects.toThrow();
  });

  it("falls back to internal_error when an error body has no envelope", async () => {
    const c = new Client(
      "/api",
      vi.fn().mockResolvedValue(json(500, { detail: "x" })),
    );
    await expect(c.start("s")).rejects.toMatchObject({
      code: "internal_error",
      status: 500,
    });
  });
});
