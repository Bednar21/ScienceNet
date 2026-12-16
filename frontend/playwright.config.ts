import { defineConfig, devices } from "@playwright/test";
import path from "node:path";

// Osobne porty i tymczasowa baza: testy E2E nie dotykają działającej aplikacji ani danych użytkownika.
const API_PORT = Number(process.env.E2E_API_PORT ?? 8100);
const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? 3100);
const root = path.resolve(__dirname, "..");
const python = path.join(root, ".venv", "Scripts", "python.exe");

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    locale: "pl-PL",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } }],
  webServer: [
    {
      command: `"${python}" -m tests.e2e_server --port ${API_PORT} --frontend-origin http://127.0.0.1:${WEB_PORT}`,
      cwd: path.join(root, "backend"),
      url: `http://127.0.0.1:${API_PORT}/health`,
      reuseExistingServer: false,
      timeout: 60_000,
      stdout: "pipe",
    },
    {
      command: `node node_modules/next/dist/bin/next start -H 127.0.0.1 -p ${WEB_PORT}`,
      cwd: __dirname,
      url: `http://127.0.0.1:${WEB_PORT}/`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        SCIENCENET_API_BASE: `http://127.0.0.1:${API_PORT}`,
        NEXT_TELEMETRY_DISABLED: "1",
        SCIENCENET_DIST_DIR: process.env.SCIENCENET_DIST_DIR ?? ".next",
      },
    },
  ],
});

export const API = `http://127.0.0.1:${API_PORT}`;
