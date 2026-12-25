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

/** A routed request sent on to the server, with its JSON answer, for a test to change before the page sees it. null
 *  when the page cancelled the request meanwhile (a newer one replaced it): there is nobody left to answer. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- whatever the route answers, changed by the test
export async function answered(r: import('@playwright/test').Route): Promise<{ res: import('@playwright/test').APIResponse; body: any } | null> {
  try { const res = await r.fetch(); return { res, body: await res.json() }; } catch { await r.abort().catch(() => {}); return null; }
}

/** The gallery opened again with only what the server answers: the page keeps the last list and shows it first, and a
 * test that changes the answers would act on the list from before them. */
export async function reloadList(page: import('@playwright/test').Page) {
  await page.addInitScript(() => { for (const k of Object.keys(localStorage)) if (k.startsWith('comfyshelf.gallery.last')) localStorage.removeItem(k); });
  await page.reload();
}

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
    const name = (e: Element) => `${e.tagName.toLowerCase()}.${String(e.className).split(' ')[0]} "${(e.textContent ?? '').trim().slice(0, 30)}"`;
    if (at) return name(at);
    // outside the window: what makes the page wider than it, the elements reaching furthest right
    const far = [...document.querySelectorAll('#root *')].map(e => [e, e.getBoundingClientRect().right] as const)
      .filter(([, r]) => r > innerWidth + 1).sort((a, b) => a[1] - b[1]).slice(0, 4).map(([e, r]) => `${name(e)} to ${Math.round(r)}`);
    return `nothing: the window is ${innerWidth} wide, the page ${document.documentElement.scrollWidth}; past its edge: ${far.join('; ') || 'nothing'}`;
  }, [x, y]);
  expect(top, `a press at (${Math.round(x)}, ${Math.round(y)}) would reach ${top} instead`).toBe('');
}

/** An entry of the menu behind the avatar at the top right (Tools, Library, Settings, Scan file system...). */
export async function menu(page: import('@playwright/test').Page, entry: string) {
  await page.getByRole('banner').getByRole('button', { name: 'Menu' }).click();
  await page.getByRole('menuitem', { name: entry, exact: true }).click();
}
