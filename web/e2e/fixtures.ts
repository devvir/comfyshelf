// Every browser test starts from the same server: whatever the test before left behind (a failed test tidies
// nothing) is put back first (tests/e2e_server.py, POST /api/test/reset). Specs import test and expect from here.
import { test as base, expect } from '@playwright/test';

export const test = base.extend<{ fresh: void }>({
  fresh: [async ({ request }, use) => {
    await request.post('/api/test/reset');
    await use();
  }, { auto: true }],
});
export { expect };
export type { Page, APIRequestContext, Locator, BrowserContext, Route } from '@playwright/test';

/** Where an element is once it has stopped moving (a scroll, a canvas fitting itself into view, a picture loading):
 * a press aimed at it lands on it, however slow the machine. */
export async function settledBox(target: import('@playwright/test').Locator) {
  let box = await target.boundingBox();
  await expect.poll(async () => {
    const now = await target.boundingBox(), same = !!now && JSON.stringify(now) === JSON.stringify(box);
    box = now;
    return same;
  }, { intervals: [100, 100, 200, 300, 500] }).toBe(true);
  return box!;
}
