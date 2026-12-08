import { expect, test } from '@playwright/test';

test('repro: a new prompt in a filtered collection shows in Compare as it arrives', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  await request.put('/api/labels', { data: { images: [it.id], collection: 'repro/coll' } });
  await page.goto('/');
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await page.locator('label', { hasText: /^Compare$/ }).click();
  await page.getByRole('textbox', { name: 'Search collection' }).fill('repro');
  await page.getByText('repro/coll').first().click();
  const cards = page.locator('[data-i]');
  await expect(cards).toHaveCount(1);
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, t0 = await total();
  await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '991', prompt: { positive: 'a brand new prompt for the repro' } } });
  await request.post('/api/test/engine?paused=false&seconds=3');
  await expect.poll(total, { timeout: 30_000 }).toBe(t0 + 1);
  await request.post('/api/test/engine?paused=true');
  for (let k = 0; k < 6; k++) { await page.waitForTimeout(1000); console.log('T', k, await cards.count()); }
  const nu = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  console.log('NEW', nu.collection, nu.own_collection, JSON.stringify((await (await request.get('/api/images', { params: { coll: 'repro/coll' } })).json()).total));
  await page.reload();
  await page.waitForTimeout(2000);
  console.log('RELOAD', await cards.count());
  await request.post('/api/test/unmake');
  await request.put('/api/labels', { data: { images: [it.id], collection: null, inherit: ['collection'] } });
});
