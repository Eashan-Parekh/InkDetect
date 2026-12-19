import { defineConfig, devices } from "@playwright/test";

/**
 * `demo` is InkDetect with made-up data in every state and no worker.
 * `live` starts empty, with the real worker and models.
 */
const PORT = process.env.DEMO_PORT ?? "8798"; // two halves of the tests can run side by side on different ports
const DEMO = `http://127.0.0.1:${PORT}`;
const LIVE = "http://127.0.0.1:8797";
const server = (mode: string, url: string) => ({
  command: `../.venv/bin/python ../tests/demo.py ${mode} ${new URL(url).port}`,
  url: `${url}/api/health`,
  timeout: 60_000,
  reuseExistingServer: false,
  gracefulShutdown: { signal: "SIGTERM" as const, timeout: 8000 },
});
const live = !!process.env.LIVE;

export default defineConfig({
  testDir: "e2e",
  outputDir: `../eval/work/playwright/${process.env.LIVE ? "live" : PORT}`,
  workers: 1,
  timeout: live ? 300_000 : 30_000,
  reporter: [["list"]],
  use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 860 }, trace: "retain-on-failure" },
  projects: live ? [{ name: "live", testMatch: /live\.spec\.ts/, use: { baseURL: LIVE } }] : [{ name: "demo", testIgnore: process.env.SHOTS ? /live\.spec\.ts/ : /(live|shots)\.spec\.ts/, use: { baseURL: DEMO } }],
  webServer: live ? server("live", LIVE) : server("serve", DEMO),
});
