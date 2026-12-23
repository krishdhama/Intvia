import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
import { join } from "node:path";
import process from "node:process";
export default defineConfig({
  outputDir: join(tmpdir(), "intvia-playwright-results"),
  testDir: "./e2e",
  testMatch: "**/*.pw.ts",
  workers: 2,
  timeout: 120000,
  use: {
    baseURL: "http://127.0.0.1:4176",
    channel: process.env.PW_CHANNEL || undefined,
    reducedMotion: "reduce",
    launchOptions: { args: ["--use-fake-device-for-media-stream"] },
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 960 } } },
    { name: "tablet", use: { viewport: { width: 820, height: 1180 } } },
    { name: "mobile", use: { viewport: { width: 390, height: 844 } } },
  ],
  webServer: {
    command:
      "node node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4176 --strictPort",
    url: "http://127.0.0.1:4176",
    reuseExistingServer: false,
  },
});
