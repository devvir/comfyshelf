// Library > Clean up: what no image uses, by kind, deleted on demand.
import { expect, test } from './fixtures';

test('Clean up lists what no image uses, by kind, and deletes it on demand', async ({ page, request }) => {
  // a tag nothing uses any more: given to a queued job (its prompt), then the job cancelled
  const first = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await request.put('/api/queue/paused', { data: { paused: true } });
  const r = await (await request.post('/api/gen/submit', { data: { image_id: first.id, seed_mode: 'list', seed_spec: '4401', prompt: { positive: 'a lighthouse on a cliff at dusk, unused' } } })).json();
  await request.put('/api/attributes/tags/values', { data: { jobs: r.prompt_ids, value: ['lighthouse-only'] } });  // its prompt, kept for it
  await request.post('/api/queue/cancel', { data: { ids: r.prompt_ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await page.goto('/#tab=tools&tool=cleanup');
  for (const t of ['Prompts', 'Collections', 'Tags', 'Other leftovers']) await expect(page.getByRole('region', { name: t })).toBeVisible();
  const prompts = page.getByRole('region', { name: 'Prompts' });
  await expect(page.getByRole('region', { name: 'Tags' }).getByText('lighthouse-only')).toBeVisible();
  const tags = page.getByRole('region', { name: 'Tags' });
  await tags.getByRole('button', { name: /^Delete \d+ tags?$/ }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByText(/^Deleted \d+ tags?\.$/)).toBeVisible();
  await expect(tags.getByText('lighthouse-only')).toHaveCount(0);
  await expect(tags.getByRole('button', { name: 'None unused' })).toBeDisabled();
  await expect(prompts.getByRole('button', { name: /^Delete \d+ prompts?$|^None unused$/ })).toBeVisible();
});
