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

/** That a press at (x, y) reaches target: the element on top there is target or inside it. Otherwise the test stops
 * and says what is on top, instead of failing later for a press that went to something else. */
export async function reaches(target: import('@playwright/test').Locator, x: number, y: number) {
  const top = await target.evaluate((el, [px, py]) => {
    const at = document.elementFromPoint(px, py);
    if (at && (at === el || el.contains(at))) return '';
    return at ? `${at.tagName.toLowerCase()}.${String(at.className).split(' ')[0]} "${(at.textContent ?? '').trim().slice(0, 40)}"` : 'nothing';
  }, [x, y]);
  expect(top, `a press at (${Math.round(x)}, ${Math.round(y)}) would reach ${top} instead`).toBe('');
}
