import { test, expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";
import process from "node:process";
import path from "node:path";
import { mockReport, mockTurn } from "../src/mock/data";
async function capture(page: Page, name: string) {
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  if (test.info().project.name === "desktop") {
    const audit = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      audit.violations.map((v) => ({
        id: v.id,
        elements: v.nodes.map((n) => n.target),
      })),
      name,
    ).toEqual([]);
  }
  if (!process.env.INTVIA_SCREENSHOTS) return;
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  const dir = path.join(
    process.env.INTVIA_SCREENSHOTS,
    test.info().project.name,
  );
  await mkdir(dir, { recursive: true });
  await page.screenshot({
    path: path.join(dir, name + ".jpg"),
    type: "jpeg",
    quality: 80,
    fullPage: true,
  });
}
test.beforeEach(async ({ context }) => {
  await context.route("**/*", (route) =>
    new URL(route.request().url()).hostname === "127.0.0.1"
      ? route.continue()
      : route.abort(),
  );
});
test("public pages, keyboard, menu and quota-free demo", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("/api/")) calls.push(r.url());
  });
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByText("Skip to content")).toBeFocused();
  if (test.info().project.name === "mobile") {
    await page.getByRole("button", { name: "Menu" }).click();
    await page.getByRole("link", { name: "Features", exact: true }).click();
    await expect(page).toHaveURL(/#features$/);
  }
  await page.getByRole("button", { name: "Show sample answer" }).click();
  await page.getByRole("button", { name: "Show follow-up" }).click();
  await expect(page.getByText(/invalidate a cached price/)).toBeVisible();
  await page.getByText("How many interviews can I start?").click();
  await expect(page.getByText(/One session per public IP/)).toBeVisible();
  await page.evaluate(() => scrollTo(0, 0));
  await capture(page, "home");
  expect(calls).toEqual([]);
  for (const [url, name] of [
    ["/about", "about"],
    ["/privacy", "privacy"],
    ["/dev/gallery", "gallery"],
    ["/missing", "404"],
  ]) {
    await page.goto(url);
    await capture(page, name);
  }
});
async function fillSetup(page: Page) {
  await page.goto("/setup");
  const input = page.locator("input[type=file]");
  await input.setInputFiles({
    name: "bad.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("example"),
  });
  await expect(page.getByRole("alert")).toBeVisible();
  await page.getByRole("button", { name: "Remove file" }).click();
  await input.setInputFiles("../samples/resume_sde1.pdf");
  await page
    .getByLabel("Job description")
    .fill(
      "Design reliable APIs and explain your engineering decisions. ".repeat(5),
    );
  await page.locator("input[value=sde1]").check();
  await capture(page, "setup");
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("button", { name: "Continue" })).toBeDisabled();
  await capture(page, "consent");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Continue" }).click();
  await capture(page, "review");
}
test("session journey with intercepted API and recorded audio", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["microphone"]);
  let events = 0,
    creates = 0,
    reads = 0,
    submittedAudio = false;
  await page.route("**/api/**", async (route) => {
    const req = route.request(),
      url = new URL(req.url()).pathname;
    if (url === "/api/sessions") {
      creates++;
      expect(
        req.postDataBuffer()?.includes(Buffer.from("job_description")),
      ).toBeTruthy();
      if (creates === 1)
        return route.fulfill({
          status: 429,
          json: { error: { code: "ip_daily_limit", message: "Used" } },
        });
      return route.fulfill({
        status: 201,
        json: { session_id: "sample", status: "preparing" },
      });
    }
    if (url.endsWith("/report"))
      return route.fulfill({
        json: { ...mockReport, expires_at: "2027-01-01T00:00:00Z" },
      });
    if (url.endsWith("/events")) {
      events++;
      const body = req.postDataBuffer();
      if (events === 1) return route.abort();
      submittedAudio ||= !!body?.includes(Buffer.from('name="audio"'));
      return route.fulfill({
        json: {
          turn: mockTurn,
          transcript: "I invalidated the cached price.",
          done: events === 4,
        },
      });
    }
    if (url.endsWith("/turn") || url.endsWith("/start"))
      return route.fulfill({ json: mockTurn });
    reads++;
    return route.fulfill({
      json: { status: reads === 1 ? "preparing" : "ready", remaining_s: 1800 },
    });
  });
  await fillSetup(page);
  const submit = page.getByRole("button", {
    name: "Submit and prepare interview",
  });
  await submit.click();
  await expect(page.getByRole("alert")).toContainText("05:30");
  await submit.click();
  await expect(
    page.getByRole("button", { name: "Start timed interview" }),
  ).toBeVisible();
  await capture(page, "preparing");
  await page.getByRole("button", { name: "Start timed interview" }).click();
  await expect(
    page.getByRole("heading", { name: mockTurn.text }),
  ).toBeVisible();
  await capture(page, "interview");
  await page
    .getByLabel("Type your answer")
    .fill("I invalidated the cached price.");
  await page.getByRole("button", { name: "Send answer" }).click();
  await page.getByRole("button", { name: "Load current question" }).click();
  await page
    .getByLabel("Type your answer")
    .fill("I invalidated the cached price.");
  await page.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByText("Your last answer")).toBeVisible();
  await page.getByRole("button", { name: "Record answer" }).click();
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible();
  await page.waitForTimeout(1200);
  await page.getByRole("button", { name: "Stop recording" }).click();
  await expect(page.getByText("Recording ready to send.")).toBeVisible();
  await page.getByRole("button", { name: "Send answer" }).click();
  await expect.poll(() => submittedAudio).toBe(true);
  await page
    .getByRole("button", { name: "End interview", exact: true })
    .click();
  await page.getByRole("button", { name: "Finish and view report" }).click();
  await expect(
    page.getByRole("heading", { name: "Your interview report" }),
  ).toBeVisible();
  await capture(page, "report");
  await page.getByRole("button", { name: "Delete my data now" }).click();
  await page.getByRole("button", { name: "Cancel" }).click();
  expect(events).toBe(4);
});
test("unavailable report, missing setup and denied microphone", async ({
  page,
}) => {
  await page.goto("/consent");
  await expect(page.getByText(/setup details are missing/)).toBeVisible();
  await page.route("**/api/**", (r) =>
    r.request().url().endsWith("/turn")
      ? r.fulfill({ json: mockTurn })
      : r.fulfill({
          status: 404,
          json: { error: { code: "session_not_found", message: "Missing" } },
        }),
  );
  await page.goto("/report/missing");
  await expect(
    page.getByRole("heading", { name: "Report unavailable" }),
  ).toBeVisible();
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () =>
      Promise.reject(new DOMException("Denied", "NotAllowedError"));
  });
  await page.goto("/interview/sample");
  await page.getByRole("button", { name: "Record answer" }).click();
  await expect(page.getByText(/Microphone unavailable/)).toBeVisible();
  await expect(page.getByLabel("Type your answer")).toBeEnabled();
});

test("refresh during upload recovers the accepted session and opening answer", async ({
  page,
}) => {
  let creates = 0,
    reads = 0;
  let cancelUpload = () => {};
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url()).pathname;
    if (url.endsWith("/health"))
      return route.fulfill({ json: { status: "ok", quota_remaining: 9000 } });
    if (url === "/api/sessions") {
      creates++;
      const key = await page.evaluate(() =>
        localStorage.getItem("intvia.pendingSession"),
      );
      if (!key) throw new Error("Missing private recovery ID");
      expect(route.request().postDataBuffer()?.includes(Buffer.from(key))).toBe(
        true,
      );
      await new Promise<void>((resolve) => {
        cancelUpload = resolve;
      });
      return route.abort().catch(() => undefined);
    }
    if (url.endsWith("/turn") || url.endsWith("/start"))
      return route.fulfill({ json: mockTurn });
    reads++;
    return route.fulfill({
      json: {
        status: reads > 1 ? "ready" : "preparing",
        opening_question: mockTurn.text,
        remaining_s: 1800,
      },
    });
  });
  await fillSetup(page);
  await page
    .getByRole("button", { name: "Submit and prepare interview" })
    .click();
  await expect.poll(() => creates).toBe(1);
  await page.reload();
  cancelUpload();
  await expect(page).toHaveURL(/preparing\//);
  await page
    .getByLabel("Draft your answer while we prepare")
    .fill("I build reliable services.");
  await page.getByRole("button", { name: "Start timed interview" }).click();
  await expect(page.getByLabel("Type your answer")).toHaveValue(
    "I build reliable services.",
  );
  expect(creates).toBe(1);
});
