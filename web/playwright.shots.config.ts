// The screenshots of the documentation (shots/, run by tools/screenshots): the page as it ships, on the browser tests'
// server, with a library drawn for them (tools/demo_library.py). Pictures of one and a half times the size, so text is
// sharp on any screen.
import { defineConfig } from '@playwright/test';
import base from './playwright.config';

process.env.E2E_LIBRARY = 'drawn';
const servers = base.webServer as { timeout?: number }[];
export default defineConfig({
  ...base, testDir: 'shots', outputDir: 'test-results-shots',
  use: { ...base.use, deviceScaleFactor: 1.5, trace: 'off' },
  webServer: servers.map(s => ({ ...s, timeout: 240_000 })) as typeof base.webServer,  // the library is drawn first
});
