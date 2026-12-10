// The browser tests (e2e/): the page in a real browser, against a real server with a demo library and a
// stand-in ComfyUI (tests/e2e_server.py). npm run e2e. The browser: Playwright's Chromium (npx playwright
// install chromium), or the Chrome installed (PW_CHANNEL=chrome).
import { defineConfig } from '@playwright/test';

const API = 8774, WEB = 8775;

export default defineConfig({
  testDir: 'e2e',
  timeout: 30_000,
  forbidOnly: !!process.env.CI,  // a test.only left in a spec must not turn the nightly run into one test
  fullyParallel: false,
  workers: 1,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${WEB}`,
    channel: process.env.PW_CHANNEL || undefined,
    viewport: { width: 1440, height: 900 },
    trace: 'retain-on-failure',
    // a returning visitor's page (on the gallery); a first visit (Start) is tested on its own (start.spec.ts)
    storageState: { cookies: [], origins: [{ origin: `http://127.0.0.1:${WEB}`, localStorage: [{ name: 'comfyshelf', value: '{"state":{"tab":"gallery"},"version":0}' }] }] },
    screenshot: 'only-on-failure',
  },
  webServer: [
    { command: `cd .. && python3 -m tests.e2e_server ${API}`, url: `http://127.0.0.1:${API}/api/jobs`, timeout: 60_000, reuseExistingServer: false },
    // PW_BUNDLE=1: the page as it ships (built, then served), not the development server
    { command: process.env.PW_BUNDLE ? `npx vite build && npx vite preview --port ${WEB}` : `npx vite --port ${WEB} --strictPort`, url: `http://127.0.0.1:${WEB}`, env: { API_URL: `http://127.0.0.1:${API}` },
      timeout: 180_000, reuseExistingServer: false },
  ],
});
