// The browser tests (e2e/): the page in a real browser, against a real server with a demo library and a
// stand-in ComfyUI (tests/e2e_server.py). npm run e2e (several runs side by side: tools/e2e). The browser: Playwright's Chromium (npx playwright
// install chromium), or the Chrome installed (PW_CHANNEL=chrome).
import { defineConfig } from '@playwright/test';

// PW_SLOT: which of several runs side by side this one is (tools/e2e). Each has its own server, library and ports.
const slot = Number(process.env.PW_SLOT || 0), API = 8774 + 2 * slot, WEB = 8775 + 2 * slot;

export default defineConfig({
  testDir: 'e2e',
  // a test of many steps takes 20 seconds on a quiet machine and two or three times that on a busy CI runner: a
  // budget that only fits a quiet machine makes a test fail by where it happens to run, not by what it finds
  timeout: 60_000,
  forbidOnly: !!process.env.CI,  // a test.only left in a spec must not turn the nightly run into one test
  fullyParallel: true,  // shards split by test, not by file (tools/e2e): every test starts from a reset, so order does not matter
  workers: 1,
  outputDir: slot ? `test-results-${slot}` : 'test-results',
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${WEB}`,
    channel: process.env.PW_CHANNEL || undefined,
    viewport: { width: 1440, height: 900 },
    // the app's worker answers the page's requests (the page without a connection): a test that stands in for the server
    // would not see them. Off, but for the tests of the worker itself (offline.spec, notify.spec).
    serviceWorkers: 'block',
    // windows and menus are where they end up at once: on a busy runner a click aimed at a button still sliding into
    // place landed beside it. (A test about something that moves asks for motion itself.)
    contextOptions: { reducedMotion: 'reduce' },
    trace: 'retain-on-failure',
    // a returning visitor's page (on the gallery); a first visit (Start) is tested on its own (start.spec.ts)
    storageState: { cookies: [], origins: [{ origin: `http://127.0.0.1:${WEB}`, localStorage: [{ name: 'comfyshelf', value: '{"state":{"tab":"gallery"},"version":0}' }] }] },
    screenshot: 'only-on-failure',
  },
  webServer: [
    { command: `cd .. && python3 -m tests.e2e_server ${API}`, url: `http://127.0.0.1:${API}/api/jobs`, timeout: 60_000, reuseExistingServer: false },
    // PW_BUNDLE=1: the page as it ships (built, then served), not the development server; PW_BUILT=1: built already
    // (tools/e2e builds once for all its runs)
    { command: process.env.PW_BUNDLE ? `${process.env.PW_BUILT ? '' : 'npx vite build && '}npx vite preview --port ${WEB}` : `npx vite --port ${WEB} --strictPort`, url: `http://127.0.0.1:${WEB}`, env: { API_URL: `http://127.0.0.1:${API}`, VITE_CACHE: `node_modules/.vite-e2e-${slot}` },
      timeout: 180_000, reuseExistingServer: false },
  ],
});
