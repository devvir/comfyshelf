// Movies (extensions/movies): a story and its cast, scenes and shots by name, what the model reads of them, queued.
import { createServer, type ServerResponse } from 'node:http';
import { expect, test } from './fixtures';

const cards = (page: import('@playwright/test').Page) => page.locator('[data-gallery] [data-i]');
type Page = import('@playwright/test').Page;
const engineHasIt = (page: Page) => page.route(/\/api\/needs$/, r => r.fulfill({ json: { missing: [], unknown: null } }));

test('a movie: begun from pictures, written by name, queued a job a scene, and found again in its tab', async ({ page, request }) => {
  test.setTimeout(120_000);
  await request.put('/api/queue/paused', { data: { paused: true } });
  await engineHasIt(page);
  let id = 0;
  try {
    await page.goto('/#tab=gallery');
    for (const k of [0, 1]) { await cards(page).nth(k).hover(); await cards(page).nth(k).locator('[data-select]').click(); }
    await cards(page).nth(0).click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Convert 2 to video' }).hover();
    await page.getByRole('menuitem', { name: 'Movie...' }).click();
    // its cast: the pictures, to be named
    const cast = page.locator('[data-member]');
    await expect(cast).toHaveCount(2);
    id = Number(/movies(?:%2F|\/)(\d+)/.exec(page.url())![1]);
    await page.getByLabel('Title', { exact: true }).fill('At the cafe');
    await cast.nth(0).getByLabel('Name', { exact: true }).fill('Paula');
    await cast.nth(1).getByLabel('Name', { exact: true }).fill('George');
    await cast.nth(1).getByLabel('Name', { exact: true }).press('Enter');
    await cast.nth(0).getByLabel('What Paula is').fill('woman');
    await cast.nth(1).getByLabel('What George is').fill('man');
    // who is in each picture is said before anything is made of it
    const asks = page.getByRole('button', { name: 'Answer...' });
    await asks.waitFor({ state: 'visible', timeout: 4000 }).catch(() => {});  // (asked a moment after the cast is written, when a picture is of somebody not said yet)
    if (await asks.count()) {
      await asks.click();
      const win = page.getByRole('dialog', { name: 'Who is in the pictures?' });
      await expect(win.locator('[data-unknown]').first()).toBeVisible();  // (its questions come a moment after the window: counted once they are there)
      for (let left = await win.locator('[data-unknown]').count(); left > 0; left--) { await win.getByRole('button', { name: 'Nobody real' }).first().click(); await expect(win.locator('[data-unknown]')).toHaveCount(left - 1); }
    }
    await expect(asks).toHaveCount(0);
    // a scene of two shots, by name; the model reads what the names stand for, and when each shot starts
    await page.getByRole('button', { name: 'Add a scene by hand' }).click();
    const one = page.locator('[data-scene="1"]');
    await one.getByLabel('Scene 1, shot 1').fill('Wide shot. Paula looks at George.');
    await one.getByRole('button', { name: 'Add shot' }).click();
    await one.getByLabel('Scene 1, shot 2').fill('Close-up of George.');
    await one.getByLabel('Length of shot 1 of scene 1').fill('4');
    await one.getByRole('button', { name: 'What the model reads' }).click();
    const reads = one.locator('[data-reads]');
    await expect(reads).toHaveValue(/<Subject 1> is the woman in <Picture 1>\./);
    await expect(reads).toHaveValue(/\[Shot 1\] Wide shot\. <Subject 1> looks at <Subject 2>\./);
    await expect(reads).toHaveValue(/\[Shot 2\] At 00:04\.000, the camera cuts to/);
    await expect(one.getByRole('img', { name: 'Paula' })).toBeVisible();
    // somebody given another name is called so in the whole script
    await cast.nth(1).getByLabel('Name', { exact: true }).fill('Jorge');
    await cast.nth(1).getByLabel('Name', { exact: true }).press('Enter');
    await expect(one.getByLabel('Scene 1, shot 2')).toHaveValue('Close-up of Jorge.');
    // a scene with no shots says so
    await page.getByRole('button', { name: 'Add scene' }).click();
    const two = page.locator('[data-scene="2"]');
    await expect(two.locator('[data-state]')).toHaveText('No shots yet');
    await expect(page.locator('[data-status]')).toHaveText('Scene 2 has no shots yet.');
    await two.getByLabel('Scene 2, shot 1').fill('Paula walks away.');
    await expect(two.locator('[data-state]')).toHaveText('Not made');
    // moved up with its handle, its words go with it
    await page.getByRole('button', { name: 'Move scene 2', exact: true }).focus();
    await page.keyboard.press('ArrowUp');
    await expect(page.getByLabel('Scene 1, shot 1')).toHaveValue('Paula walks away.');
    const queue = page.getByRole('button', { name: /^Queue 2/ });
    await queue.click();
    await expect(page.getByText(/2 scenes accepted/)).toBeVisible();
    await expect(page.locator('[data-state]').first()).not.toContainText('Not made');
    // elsewhere and back: the tab is there, with all of it; closed, the movie is in the list
    await page.getByRole('tab', { name: 'Gallery' }).click();
    await page.getByRole('tab', { name: 'At the cafe' }).click();
    await expect(page.getByLabel('Scene 2, shot 2')).toHaveValue('Close-up of Jorge.');
    await page.reload();
    await expect(page.getByLabel('Scene 2, shot 2')).toHaveValue('Close-up of Jorge.');
    await page.getByRole('button', { name: 'All movies' }).click();
    const listed = page.locator('[data-movie]').filter({ hasText: 'At the cafe' });
    await expect(listed).toContainText('0 of 2 scenes made');
    await listed.getByRole('button', { name: 'Delete At the cafe' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
    await expect(listed).toHaveCount(0);
  } finally {
    if (id) await request.delete(`/api/x/movies/movies/${id}`);
    await request.post('/api/queue/adding/stop');
    await request.post('/api/queue/clear');
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('a movie changed in another tab is shown as it is now, and what is typed is not lost on leaving', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Two tabs' } })).json();
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    const story = page.getByLabel('Story', { exact: true });
    await story.fill('Paula waits.');
    await page.getByRole('tab', { name: 'Gallery' }).click();  // at once: before the moment it waits to save
    await expect.poll(async () => (await (await request.get(`/api/x/movies/movies/${m.id}`)).json()).story).toBe('Paula waits.');
    await page.getByRole('tab', { name: 'Two tabs' }).click();
    let now: { path: string } | undefined;
    await expect.poll(async () => (now = await (await request.get(`/api/x/movies/movies/${m.id}`)).json())!.path).not.toBe('');  // (the page has chosen the video model: nothing of its own is left to save)
    expect((await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...now, story: 'Paula leaves.' } })).ok()).toBe(true);
    await expect(story).toHaveValue('Paula leaves.');
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('a scene that has its video shows it in the side panel, and the movie is opened from the video', async ({ page, request }) => {
  const as = (x: object) => ({ ...x, path: 'videos/default/clip.webm', file: '/clip.webm' });  // the tests' library has no video: its first picture as one
  await page.route(/\/api\/images\?/, async r => { const a = await r.fetch(), body = await a.json(); if (body.items?.[0]) body.items[0] = as(body.items[0]); await r.fulfill({ response: a, json: body }); });
  const video = (await (await request.get('/api/images?limit=1')).json()).items[0];
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Made' } })).json();
  try {
    const saved = await (await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, scenes: [{ place: 'A road', shots: [{ text: 'A car passes.' }] }] } })).json();
    await page.route(new RegExp(`/api/x/movies/movies/${m.id}$`), r => r.fulfill({ json: { ...saved, to_make: 0, scenes: [{ ...saved.scenes[0], state: 'done', problem: null, video: { id: video.id, thumb: video.thumb, file: video.file } }] } }));
    await page.route(/\/api\/x\/movies\/videos$/, r => r.fulfill({ json: { of: { [video.id]: m.id }, open: [] } }));
    await page.goto('/#tab=gallery');
    const menu = async () => { await page.keyboard.press('Escape'); await page.locator('[data-gallery] [data-i="0"]').click({ button: 'right' }); return page.getByRole('menuitem', { name: 'Open its movie' }); };
    await expect(async () => { await expect(await menu()).toBeVisible({ timeout: 500 }); }).toPass();
    await page.getByRole('menuitem', { name: 'Open its movie' }).click();
    await page.getByRole('button', { name: "Scene 1's video" }).click();
    await expect(page.getByRole('complementary', { name: 'Details' })).toContainText('Full graph');
    await expect(page.locator('[data-scene="1"]')).toBeVisible();
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('the card of a scene of a movie not finished: a click its side panel as any card, its movie from the panel and from its menu', async ({ page, request }) => {
  const picture = (await (await request.get('/api/images?limit=1')).json()).items[0], m = await (await request.post('/api/x/movies/movies', { data: { title: 'Not finished' } })).json();
  let open = [picture.id];
  try {
    await page.route(/\/api\/x\/movies\/videos$/, r => r.fulfill({ json: { of: { [picture.id]: m.id }, open } }));
    await page.goto('/#tab=gallery');
    const card = page.locator('[data-gallery] [data-i="0"]'), panel = page.getByRole('complementary', { name: 'Details' }), title = page.getByLabel('Title', { exact: true });
    await expect(card.locator('[data-stands]')).toBeVisible();
    await card.click({ position: { x: 24, y: 24 } });
    await expect(panel).toBeVisible();
    await page.waitForTimeout(400);
    await expect(title).toHaveCount(0);  // the click opened nothing else
    await panel.getByRole('button', { name: 'Open the movie' }).click();
    await expect(title).toHaveValue('Not finished');
    // open already: the same tab, from the card's menu
    await page.getByRole('tab', { name: 'Gallery' }).click();
    await page.keyboard.press('Escape');
    await card.click({ button: 'right', position: { x: 24, y: 24 } });
    await page.getByRole('menuitem', { name: 'Open its movie' }).click();
    await expect(title).toHaveValue('Not finished');
    await expect(page.locator('[role=tab][data-tab^="movies"]')).toHaveCount(1);
    // finished: a card as any other
    open = [];
    await page.goto('/#tab=gallery');
    await page.reload();
    await expect(card).toBeVisible();
    await expect(card.locator('[data-stands]')).toHaveCount(0);
    await card.click({ position: { x: 24, y: 24 } });
    await expect(panel).toBeVisible();
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('one scene is asked for alone, and the video it had stays in sight', async ({ page, request }) => {
  const picture = (await (await request.get('/api/images?limit=1')).json()).items[0], m = await (await request.post('/api/x/movies/movies', { data: { title: 'One by one' } })).json();
  try {
    await engineHasIt(page);
    const saved = await (await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, scenes: [{ place: 'A road', shots: [{ text: 'A car passes.' }] }, { place: 'A yard', shots: [{ text: 'Rain.' }] }] } })).json();
    const video = { id: picture.id, thumb: picture.thumb, file: picture.file }, asked: unknown[] = [];
    let old = false;
    const shown = () => ({ ...saved, rev: saved.rev, to_make: 1, scenes: saved.scenes.map((x: object, i: number) => ({ ...x, problem: null, video, state: i || !old ? 'done' : 'running', stale: i === 1, old: !i && old })) });
    await page.route(new RegExp(`/api/x/movies/movies/${m.id}$`), r => r.fulfill({ json: shown() }));
    await page.route(new RegExp(`/api/x/movies/movies/${m.id}/make$`), r => { asked.push(r.request().postDataJSON()); old = true; return r.fulfill({ json: { movie: shown(), queued: { sent: 1, adding: 0, failed: 0, skipped: 0 } } }); });
    await page.goto(`/#tab=movies%2F${m.id}`);
    const one = page.locator('[data-scene="1"]'), two = page.locator('[data-scene="2"]');
    await expect(two.getByRole('button', { name: 'Make this scene' })).toBeEnabled();  // changed since its video
    await one.getByRole('button', { name: 'Make again' }).click();
    await expect(one.getByRole('button', { name: "Scene 1's video" })).toHaveAttribute('data-old', 'true');
    await expect(two.getByRole('button', { name: "Scene 2's video" })).not.toHaveAttribute('data-old', 'true');
    expect(asked).toEqual([{ front: false, again: [saved.scenes[0].id] }]);
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('the story has the page until there are scenes, then shares it with them; a divider says how much, and is kept', async ({ page, request }) => {
  await page.setViewportSize({ width: 2000, height: 1000 });
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Room' } })).json();
  const size = async (of: import('@playwright/test').Locator) => (await of.boundingBox())!;
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    const story = page.getByLabel('Story', { exact: true });
    await expect(story).toBeVisible();
    const alone = await size(story);
    expect(alone.width).toBeGreaterThan(1500);
    expect(alone.height).toBeGreaterThan(700);
    await page.getByRole('button', { name: 'Add a scene by hand' }).click();
    const shot = page.getByLabel('Scene 1, shot 1');
    await shot.fill('Wide shot. Paula and George sit at a table by the window, and the rain runs down the glass while neither of them says anything at all for a long time.');
    const shared = await size(story), before = await size(shot);
    expect(shared.width).toBeLessThan(800);
    expect(shared.height).toBeGreaterThan(700);
    // the divider dragged to the right: the story wider, and a shot that breaks into more lines shows all of them
    const divider = page.getByRole('separator', { name: 'Resize the story' }), at = await size(divider);
    await page.mouse.move(at.x + 3, 500); await page.mouse.down(); await page.mouse.move(at.x + 500, 500, { steps: 4 }); await page.mouse.up();
    await expect.poll(async () => (await size(story)).width).toBeGreaterThan(shared.width + 400);
    await expect.poll(async () => (await size(shot)).height).toBeGreaterThan(before.height);
    expect(await shot.evaluate(el => el.scrollHeight <= el.clientHeight + 1)).toBe(true);
    const wide = (await size(story)).width;
    await page.reload();
    await expect.poll(async () => Math.round((await size(story)).width / 10)).toBe(Math.round(wide / 10));
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('two people cut out of one picture: a box dragged around each, and only that part is theirs', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Two of them' } })).json();
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    await page.getByRole('button', { name: 'Add to the cast' }).click();
    await page.getByRole('menuitem', { name: 'From pictures...' }).click();
    const picker = page.getByRole('dialog', { name: 'Add to the cast' });
    await picker.locator('button[aria-pressed]').first().click();
    await picker.getByRole('button', { name: 'Add', exact: true }).click();
    const win = page.getByRole('dialog', { name: 'Who is in the picture?' }), picture = win.getByRole('img', { name: 'The picture' });
    await expect(win.getByText('Whole picture')).toBeVisible();
    await expect.poll(async () => (await picture.boundingBox())!.height).toBeGreaterThan(200);
    const drag = async (from: [number, number], to: [number, number]) => {
      const r = (await picture.boundingBox())!, at = ([x, y]: [number, number]) => [r.x + r.width * x, r.y + r.height * y] as const;
      await page.mouse.move(...at(from)); await page.mouse.down(); await page.mouse.move(...at(to), { steps: 5 }); await page.mouse.up();
    };
    await drag([0.05, 0.1], [0.45, 0.9]);
    await win.getByLabel('Name 1').fill('Paula');
    await drag([0.55, 0.1], [0.95, 0.6]);  // around somebody else: a row of their own
    await expect(win.locator('[data-taken]')).toHaveCount(2);
    await win.getByLabel('Name 2').fill('George');
    // the second one made taller by its bottom side
    const box = win.getByRole('group', { name: 'Part: George' });
    await drag([0.75, 0.6], [0.75, 0.9]);
    await box.press('ArrowRight');
    await win.getByRole('button', { name: 'Add to the cast' }).click();
    await expect(page.locator('[data-member]')).toHaveCount(2);
    const saved = async () => (await (await request.get(`/api/x/movies/movies/${m.id}`)).json()).cast as { name: string; picture: number; box: number[]; thumb: string }[];
    await expect.poll(async () => (await saved()).map(x => x.name)).toEqual(['Paula', 'George']);
    const [paula, george] = await saved();
    expect(paula.picture).toBe(george.picture);
    const near = (a: number[], b: number[]) => a.every((v, i) => Math.abs(v - b[i]) < 0.02);
    expect(near(paula.box, [0.05, 0.1, 0.4, 0.8]), JSON.stringify(paula.box)).toBe(true);
    expect(near(george.box, [0.56, 0.1, 0.4, 0.8]), JSON.stringify(george.box)).toBe(true);
    expect((await request.get(george.thumb)).headers()['content-type']).toBe('image/webp');
    // opened again from the cast: the whole picture once more
    await page.getByRole('button', { name: 'Picture of Paula' }).click();
    const again = page.getByRole('dialog', { name: 'Picture of Paula' });
    await again.getByRole('button', { name: 'Remove the part: Paula' }).click();
    await again.getByRole('button', { name: 'Done' }).click();
    await expect.poll(async () => (await saved())[0].box).toBe(null);
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('what an extension needs and does not have is offered where it is needed, and in Settings', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Needs', path: 'local:shelf/Video/h3_reference_to_video.json' } })).json();
  try {
    await page.route(/\/api\/needs\/sizes/, r => r.fulfill({ json: Object.fromEntries(new URL(r.request().url()).searchParams.getAll('url').map(u => [u, 21.5e9])) }));
    await page.goto(`/#tab=movies%2F${m.id}`);
    const button = page.getByRole('button', { name: /^Download \d+ missing models\.\.\./ });  // the tests' engine has none of them
    await button.click();
    const win = page.getByRole('dialog', { name: 'What is missing' });
    await expect(win.getByText(/minimax_h3_ref2va\S*\.safetensors/).first()).toBeVisible();
    await expect(win.getByText(/21\.5 GB/).first()).toBeVisible();
    await expect(win.getByRole('button', { name: 'Download', exact: true }).first()).toBeEnabled();
    await expect(win.getByRole('button', { name: 'Download all' })).toBeVisible();
    // had meanwhile: the button goes by itself
    await engineHasIt(page);
    await page.keyboard.press('Escape');
    await page.reload();
    await expect(page.getByLabel('Story', { exact: true })).toBeVisible();
    await expect(button).toHaveCount(0);
    await page.unroute(/\/api\/needs$/);
    await page.getByRole('button', { name: 'Menu' }).click();
    await page.getByRole('menuitem', { name: 'Settings' }).click();
    await page.getByRole('dialog').getByText('Extensions', { exact: true }).first().click();
    await expect(page.getByRole('row', { name: /^Movies/ }).getByText('Making the scenes')).toBeVisible();
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

/** A language model server the tests answer for: what is asked, and its answer, a line at a time when held. */
async function writer(request: import('@playwright/test').APIRequestContext) {
  const asked: { text: string; answer: ServerResponse }[] = [];
  let by: ((text: string) => string) | null = null;
  const server = createServer((q, r) => {
    if (q.url === '/api/tags') { r.end(JSON.stringify({ models: [{ name: 'gemma4:latest' }] })); return; }
    let body = '';
    q.on('data', d => { body += d; }).on('end', () => {
      const text = (JSON.parse(body).messages as { content: string }[]).map(m => m.content).join('\n---\n');
      r.writeHead(200); r.flushHeaders();
      asked.push({ text, answer: r });
      if (by) r.end(JSON.stringify({ message: { content: by(text) } }) + '\n');
    });
  });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  await request.put('/api/prefs', { data: { key: 'comfy.writing.server', value: `http://127.0.0.1:${(server.address() as { port: number }).port}` } });
  return { asked, answers: (f: typeof by) => { by = f; }, say: (content: string) => asked.at(-1)!.answer.write(JSON.stringify({ message: { content } }) + '\n'),
    end: async () => { await request.put('/api/prefs', { data: { key: 'comfy.writing.server', value: null } }); server.closeAllConnections(); server.close(); } };
}
/** gemma4 chosen to write with (other tests may have put another here). */
async function chosen(page: Page) {
  const models = page.getByLabel('Language model', { exact: true }).first();
  if (await models.count()) { await models.click(); await page.getByRole('option', { name: 'gemma4' }).click(); }
}
const PLAN = 'TITLE: Late again\nPERSON: Ana | woman | in her thirties, curly hair, a green coat | warm\nSCENE 8s: a school hallway, morning | Ana and Luis cross. Nobody else is there.\nSCENE 6s: the staff room | Ana finds a note.';

test('a story is planned and its scenes written: the words are shown as they come, it can be stopped, what is typed meanwhile stays', async ({ page, request }) => {
  const w = await writer(request), m = await (await request.post('/api/x/movies/movies', { data: {} })).json();
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    const write = page.getByRole('button', { name: 'Write the movie' }), box = async () => (await write.boundingBox())!.y, story = page.getByLabel('Story', { exact: true });
    await story.fill('Two teachers cross in the hallway.');
    await expect(write).toBeEnabled();
    await chosen(page);
    await expect(page.getByText('Download the missing model')).toHaveCount(0);  // the server's is one to write with
    const at = await box();
    await write.click();
    await expect.poll(() => w.asked.length).toBe(1);
    w.say('SCENE 8s: a school hallway\n');
    await expect(page.locator('[data-written]')).toContainText('SCENE 8s: a school hallway');
    expect(await box()).toBe(at);  // the words take their room from the story, not from what is below
    await page.getByRole('button', { name: 'Stop' }).click();
    await expect(page.locator('[data-written]')).toHaveCount(0);
    await expect(page.locator('[data-scene]')).toHaveCount(0);
    w.say('x');  // (the connection is let go of at its next word)
    // the plan comes, then both scenes are written side by side
    await write.click();
    await expect.poll(() => w.asked.length).toBe(2);
    w.say(PLAN); w.asked[1].answer.end();
    await expect(page.getByLabel('Title', { exact: true })).toHaveValue('Late again');
    await expect(page.locator('[data-member="Ana"]')).toHaveCount(1);
    await expect(page.getByLabel('What happens in scene 2')).toHaveValue('Ana finds a note.');
    await expect.poll(() => w.asked.length).toBe(4);
    await expect(page.locator('[data-scene="1"] [data-state]')).toHaveText('Being written');
    const of = (n: number) => w.asked.slice(2).find(x => x.text.includes(`Write scene ${n}:`))!.answer;
    await story.click(); await page.keyboard.press('Control+End'); await page.keyboard.type(' They are late.');
    of(2).end(JSON.stringify({ message: { content: 'SHOT 3s | close-up, push in | Ana opens the note. | paper' } }) + '\n');
    await expect(page.getByLabel('Scene 2, shot 1')).toHaveValue('Ana opens the note.');
    await expect(page.getByRole('button', { name: 'Camera of shot 1 of scene 2' })).toHaveText('Close-up · Push in · Sound');
    of(1).end(JSON.stringify({ message: { content: 'SHOT 4s | wide shot | Ana and Luis cross.\nSHOT 3s | | Ana says: "Late again."' } }) + '\n');
    await expect(page.getByLabel('Scene 1, shot 2')).toHaveValue('Ana says: "Late again."');
    await expect(page.locator('[data-written]')).toHaveCount(0);
    await expect(story).toHaveValue('Two teachers cross in the hallway. They are late.');
    await expect.poll(async () => (await (await request.get(`/api/x/movies/movies/${m.id}`)).json()).story).toContain('They are late.');
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); await w.end(); }
});

test('the script is changed as asked, looked over, and taken back', async ({ page, request }) => {
  const w = await writer(request), m = await (await request.post('/api/x/movies/movies', { data: { title: 'Notes' } })).json();
  w.answers(t => t.includes('What is asked:') ? 'SCENE 1 6s: a hallway | A dog runs in.\nSHOT 4s | wide shot | A dog runs in.'
    : t.includes('Write scene ') ? 'SHOT 5s | | Ana laughs at the dog.' : 'SCENE 1 | Nobody reacts to the dog. | Ana laughs at it.');
  try {
    await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, scenes: [{ place: 'a hallway', shots: [{ text: 'Ana walks.' }] }, { place: 'a yard', shots: [{ text: 'Rain.' }] }] } });
    await page.goto(`/#tab=movies%2F${m.id}`);
    const shot = page.getByLabel('Scene 1, shot 1'), undo = page.getByRole('button', { name: 'Undo', exact: true });
    await expect(shot).toHaveValue('Ana walks.');
    await chosen(page);
    await expect(undo).toBeDisabled();
    await page.getByLabel('What should change').fill('Add a dog');
    await page.getByRole('button', { name: 'Change', exact: true }).click();
    await expect(shot).toHaveValue('A dog runs in.');
    await expect(page.getByLabel('Scene 2, shot 1')).toHaveValue('Rain.');
    await undo.click();
    await expect(shot).toHaveValue('Ana walks.');
    await expect(undo).toBeDisabled();
    // looked over: what is found can be fixed one by one
    await page.getByRole('button', { name: 'Look it over' }).click();
    const found = page.locator('[data-found]');
    await expect(found).toContainText('Scene 1. Nobody reacts to the dog.');
    await found.getByRole('button', { name: 'Fix: Nobody reacts to the dog.' }).click();
    await expect(shot).toHaveValue('Ana laughs at the dog.');
    expect(w.asked.at(-1)!.text).toContain('Ana laughs at it.');
    await expect(found).toHaveCount(0);
    // and any earlier script is there to go back to
    await page.getByRole('button', { name: 'Earlier scripts' }).click();
    const win = page.getByRole('dialog', { name: 'Earlier scripts' });
    await win.locator('[data-version]').filter({ hasText: 'Before scene 1 was written again' }).getByRole('button', { name: 'Go back to it' }).click();
    await expect(win).toHaveCount(0);
    await expect(shot).toHaveValue('Ana walks.');
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); await w.end(); }
});

test('what the movie is to be: a type, a look, or words of its own; how a shot is filmed; another model', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Brief', path: 'local:shelf/Video/h3_reference_to_video.json' } })).json();
  const saved = async () => (await request.get(`/api/x/movies/movies/${m.id}`)).json();
  const pick = async (label: string, option: string | RegExp, within: Page | import('@playwright/test').Locator = page) => { await within.getByLabel(label, { exact: true }).first().click(); await page.getByRole('option', { name: option }).first().click(); };
  try {
    await engineHasIt(page);
    await page.goto(`/#tab=movies%2F${m.id}`);
    await pick('Type', 'Horror');
    await pick('Look', 'Black and white');
    await pick('Length', 'About 1 minute');
    await page.getByLabel('What you are after').fill('A slow dread');
    await expect(page.getByText(/Also in every scene: .*[Bb]lack/)).toBeVisible();
    await expect.poll(async () => { const { brief: b } = await saved(); return [b.kind, b.style, b.seconds, b.tone]; }).toEqual(['horror', 'bw', 60, 'A slow dread']);
    await pick('Type', 'Custom');
    await page.getByLabel('Type, in your own words').fill('A sitcom in the style of the nineties');
    await expect.poll(async () => (await saved()).brief.kind_text).toBe('A sitcom in the style of the nineties');
    // a shot: how close, how the camera moves, and words of one's own
    await page.getByRole('button', { name: 'Add a scene by hand' }).click();
    await page.getByLabel('Scene 1, shot 1').fill('A door opens.');
    const camera = page.getByRole('button', { name: 'Camera of shot 1 of scene 1' });
    await camera.click();
    const panel = page.getByRole('dialog').filter({ has: page.getByLabel('Seen', { exact: true }) });
    await pick('Seen', /^Close-up/, panel);
    await pick('Camera', 'Custom', panel);
    await panel.getByLabel('Camera, in your own words').fill('the camera falls to the floor');
    await page.keyboard.press('Escape');
    await expect(camera).toHaveText('Close-up · the camera falls to the floor');
    await page.getByRole('button', { name: 'What the model reads' }).click();
    const reads = page.locator('[data-reads]');
    await expect(reads).toHaveValue(/close-up/);
    await expect(reads).toHaveValue(/integrated_multimodal_description:/);
    // who else is there; and what is said in every scene, changed and put back
    await page.getByLabel('Around scene 1').fill('Students walk past.');
    await expect(reads).toHaveValue(/Students walk past\./);
    await expect(reads).toHaveValue(/People face the way they move\./);
    await page.getByRole('button', { name: 'Settings...' }).click();
    const win = page.getByRole('dialog', { name: 'Movie settings' });
    const always = win.getByLabel('Rules for every scene', { exact: true });
    await always.fill('Nobody smiles.');
    await expect.poll(async () => (await saved()).scenes[0].told).toContain('Nobody smiles.');
    await win.getByRole('button', { name: 'Reset' }).click();
    await expect(always).toHaveValue(/^People face the way they move/);
    // another video model: the same script, told its way
    await pick('Model', 'LTX-2.5', win);
    await expect.poll(async () => (await saved()).maker).toBe('ltx25');
    await expect(win.getByLabel('Longest scene')).toBeVisible();
    await win.getByRole('button', { name: 'Done' }).click();
    await expect(reads).not.toContainText('integrated_multimodal_description:');
    await expect(reads).toHaveValue(/A door opens\./);
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('Ctrl+Tab and Alt+W leave a movie while its story is being typed; what was typed is there on coming back', async ({ page, request }) => {
  await page.addInitScript(() => {  // the installed app, which gets Ctrl+Tab (a browser keeps it)
    const real = window.matchMedia.bind(window);
    window.matchMedia = (q: string) => q.includes('display-mode: standalone') ? { ...real(q), matches: true, media: q } as MediaQueryList : real(q);
  });
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Keys' } })).json();
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    const story = page.getByLabel('Story', { exact: true }), on = page.locator('header [role=tab][aria-selected=true]');
    await story.fill('Two teachers cross.');
    await page.keyboard.press('Control+Shift+Tab');
    await expect(on).toContainText('Explore');
    await page.keyboard.press('Control+Tab');
    await expect(on).toContainText('Keys');
    await expect(story).toHaveValue('Two teachers cross.');
    await story.click();
    await page.keyboard.press('Control+Tab');
    await expect(on).toContainText('Start');
    await page.keyboard.press('Control+Shift+Tab');
    await story.click();
    await page.keyboard.press('Alt+w');
    await expect(page.getByRole('tab', { name: 'Keys' })).toHaveCount(0);
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); }
});

test('the movies from their icon: a menu to begin one, open one, and set what new ones start with', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'At the harbour' } })).json();
  try {
    await page.goto('/#tab=gallery');
    const icon = page.getByRole('button', { name: 'Movies', exact: true });
    await icon.click({ button: 'right' });
    await expect(page.getByRole('menuitem', { name: 'New movie', exact: true })).toBeVisible();
    await page.getByRole('menuitem', { name: 'Open', exact: true }).hover();
    await page.getByRole('menuitem', { name: 'At the harbour' }).click();
    await expect(page.getByLabel('Title', { exact: true })).toHaveValue('At the harbour');
    // what new movies start with, without a movie open
    await icon.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Settings for new movies...' }).click();
    const win = page.getByRole('dialog', { name: 'Settings for new movies' });
    await win.getByRole('tab', { name: 'Writing' }).click();
    await win.getByLabel('Language of the dialogue').fill('Spanish');
    await win.getByRole('button', { name: 'Done' }).click();
    await expect.poll(async () => (await (await request.get('/api/x/movies/defaults')).json()).brief.speech).toBe('Spanish');
    // the same from their first page
    await icon.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'All movies' }).click();
    await page.getByRole('button', { name: 'Settings for new movies...' }).click();
    await expect(win).toBeVisible();
    await win.getByRole('button', { name: 'Reset' }).click();
    await page.getByRole('dialog', { name: 'Reset the settings for new movies?' }).getByRole('button', { name: 'Reset' }).click();
    await expect.poll(async () => (await (await request.get('/api/x/movies/defaults')).json()).own).toBe(false);
  } finally { await request.delete(`/api/x/movies/movies/${m.id}`); await request.delete('/api/x/movies/defaults'); }
});

test('what the models are told is read and changed, for every movie or for one, and put back', async ({ page, request }) => {
  await engineHasIt(page);
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Told', path: 'local:shelf/Video/h3_reference_to_video.json' } })).json();
  const told = async (id = m.id) => (await (await request.get(`/api/x/movies/movies/${id}`)).json()).scenes[0].told as string;
  try {
    await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, story: 'Rain falls.', scenes: [{ place: 'A road', shots: [{ text: 'Rain falls.' }] }] } });
    await page.goto(`/#tab=movies%2F${m.id}`);
    await page.getByRole('button', { name: 'Settings...' }).click();
    const win = page.getByRole('dialog', { name: 'Movie settings' });
    // the templates: the one used, others, and the canvas
    await win.getByRole('tab', { name: 'Templates' }).click();
    await expect(win.getByRole('button', { name: 'Open in canvas' })).toHaveCount(3);
    // the wording: for every movie, then for this one
    await win.getByRole('tab', { name: 'Prompt wording' }).click();
    await expect(win.locator('[data-reach]:visible')).toHaveText('A change here is for this movie only. Reset puts back what every movie uses.');  // it opens on this movie's own
    await win.getByText('Every movie', { exact: true }).locator('visible=true').click();
    await expect(win.locator('[data-reach]:visible')).toContainText('every movie you have and every new one');
    await win.getByRole('button', { name: 'Nobody speaks' }).click();
    const text = win.locator('[data-text="movies.said/voices.none"]');
    await text.getByLabel('Text').fill('Not a word.');
    await expect(text.getByText('Saved')).toBeVisible();
    expect(await told()).toContain('Not a word.');
    await expect(text.getByText('Changed')).toBeVisible();
    await win.getByText('This movie', { exact: true }).locator('visible=true').click();
    await text.getByLabel('Text').fill('Silence.');
    await expect.poll(() => told()).toContain('Silence.');
    await win.getByText('Every movie', { exact: true }).locator('visible=true').click();
    await expect(text.getByLabel('Text')).toHaveValue('Not a word.');
    await text.getByRole('button', { name: 'Reset' }).click();
    await expect(text.getByLabel('Text')).toHaveValue('Nobody speaks.');
    // a type of movie of one's own, there to choose at once
    await win.getByRole('tab', { name: 'Instructions' }).click();
    await win.getByText('Every movie', { exact: true }).locator('visible=true').click();  // a type of movie is for every movie
    await win.locator('[data-set="movies.kinds"]').getByRole('button', { name: 'Add' }).click();
    const name = page.getByRole('dialog', { name: 'New type of movie' });
    await name.getByLabel('Name').fill('Telenovela');
    await name.getByRole('button', { name: 'Add' }).click();
    await win.getByLabel('Notes for the writer').fill('Everybody has a secret.');
    await expect(win.getByText('Saved')).toBeVisible();
    // what would be asked, whole
    await win.getByRole('button', { name: 'Preview...' }).click();
    const asking = page.getByRole('dialog', { name: 'What would be asked' });
    await expect(asking.getByText('You are a film director and screenwriter.')).toBeVisible();
    await expect(asking.getByText('Rain falls.')).toBeVisible();
    await page.keyboard.press('Escape');
    await win.getByRole('button', { name: 'Done' }).click();
    // a scene in words of one's own
    await page.getByRole('button', { name: 'What the model reads' }).click();
    const reads = page.getByLabel('What the model reads of scene 1');
    await reads.fill('Only rain.');
    await expect.poll(() => told()).toBe('Only rain.');
    await expect(page.getByText('The video model reads this scene in your own words.')).toBeVisible();
    await page.locator('[data-scene="1"]').getByRole('button', { name: 'Reset' }).click();
    await expect.poll(() => told()).toContain('[Shot 1]');
  } finally {
    await request.delete(`/api/x/movies/movies/${m.id}`);
    for (const set of await (await request.get('/api/texts')).json()) for (const e of set.entries) if (e.own || e.changed) await request.delete(`/api/texts/${set.id}/${e.id}`);
  }
});

test('Movies keeps pictures of its own: one from the device never goes to the gallery, one of the gallery is taken as another picture', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Its own pictures' } })).json();
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const mine = async () => await (await request.get('/api/owned/movies')).json() as { id: number; width: number }[];
  const before = await total(), had = (await mine()).map(x => x.id);
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    await page.getByRole('button', { name: 'Add to the cast' }).click();
    await page.getByRole('menuitem', { name: 'From pictures...' }).click();
    const picker = page.getByRole('dialog', { name: 'Add to the cast' }), from = picker.getByRole('radiogroup', { name: 'Pictures of' });
    await expect(from).toBeVisible();
    // a picture of this test's own: drawn by the page, so no other test's file is the same
    const png = await page.evaluate(() => { const c = document.createElement('canvas'); c.width = 96; c.height = 64; const g = c.getContext('2d')!; g.fillStyle = '#2a6'; g.fillRect(0, 0, 96, 64); g.fillStyle = '#fff'; g.fillText(String(Math.random()), 4, 30); return c.toDataURL('image/png').split(',')[1]; });
    await picker.getByLabel('Files from your device').setInputFiles({ name: 'uncle.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') });
    await expect(picker.locator('button[aria-pressed="true"]')).toHaveCount(1, { timeout: 30_000 });  // kept, shown among Movies' own, and chosen
    await expect(from.getByRole('radio', { name: 'Movies' })).toBeChecked();
    // and one of the gallery beside it
    await from.getByText('Gallery').click();
    await picker.locator('button[aria-pressed="false"]').first().click();
    await picker.getByRole('button', { name: 'Add', exact: true }).click();
    const win = page.getByRole('dialog', { name: 'Who is in the picture?' });
    await expect(win.getByRole('img', { name: 'The picture' })).toBeVisible();
    const now = (await mine()).filter(x => !had.includes(x.id));
    expect(now).toHaveLength(2);                    // both are Movies' own now
    expect(now.some(x => x.width === 96)).toBe(true);
    expect(await total()).toBe(before);             // and the gallery has what it had: nothing added, nothing taken away
  } finally {
    for (const x of (await mine()).filter(x => !had.includes(x.id))) await request.delete(`/api/owned/movies/${x.id}`);
    await request.delete(`/api/x/movies/movies/${m.id}`);
  }
});

test('a movie copied in All movies: another one written the same, opened at once, and the first as it was', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'The first one' } })).json();
  const ids: number[] = [m.id];
  try {
    await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, story: 'A man finds a letter.', scenes: [{ place: 'A kitchen, in the morning', about: '', around: '', shots: [{ text: 'A man opens a letter.' }] }] } });
    await page.goto('/#tab=movies');
    const listed = page.locator(`[data-movie="${m.id}"]`);
    await listed.hover();
    await listed.getByRole('button', { name: 'Copy The first one' }).click();
    await expect(page.getByLabel('Title', { exact: true })).toHaveValue('The first one (copy)');  // opened
    await expect(page.getByLabel('Place of scene 1')).toHaveValue('A kitchen, in the morning');
    const all = await (await request.get('/api/x/movies/movies')).json() as { id: number; title: string }[];
    const made = all.find(x => x.title === 'The first one (copy)')!;
    ids.push(made.id);
    expect(all.filter(x => x.title === 'The first one')).toHaveLength(1);
    expect((await (await request.get(`/api/x/movies/movies/${made.id}`)).json()).story).toBe('A man finds a letter.');
  } finally { for (const id of ids) await request.delete(`/api/x/movies/movies/${id}`); }
});

test('a picture created for Movies: New task from words, and what is made is kept with Movies\' pictures, never in the gallery', async ({ page, request }) => {
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'A place of its own' } })).json();
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const mine = async () => await (await request.get('/api/owned/movies')).json() as { id: number }[];
  const before = await total(), had = (await mine()).map(x => x.id);
  try {
    await request.post('/api/test/engine?paused=false&seconds=0.1');
    await page.goto(`/#tab=movies%2F${m.id}`);
    await page.getByRole('button', { name: 'Add to the places' }).click();
    await page.getByRole('menuitem', { name: 'Create a picture...' }).click();
    const task = page.getByRole('dialog', { name: /New task/ });
    await expect(task.getByText('a picture for Movies')).toBeVisible();
    await expect(task.getByText('The pictures are made for Movies. They are kept there, not in the gallery.')).toBeVisible();
    await expect(task.getByRole('radiogroup', { name: 'Seeds' })).toBeVisible();
    // (queued as the window does, with a prompt of this test's own)
    const sent = await request.post('/api/gen/submit', { data: { blank: true, owner: 'movies', prompt: { positive: `an empty cafe at dusk ${Date.now()}` }, seed_mode: 'list', seed_spec: '77123' } });
    expect(sent.ok(), await sent.text()).toBe(true);
    await expect.poll(async () => (await mine()).filter(x => !had.includes(x.id)).length, { timeout: 40_000 }).toBe(1);
    await expect.poll(total, { timeout: 15_000 }).toBe(before);  // made, and not the gallery's
    // and it is there to choose, under Movies
    await task.getByRole('button', { name: 'Close' }).click();
    await page.getByRole('button', { name: 'Add to the cast' }).click();
    await page.getByRole('menuitem', { name: 'From pictures...' }).click();
    const picker = page.getByRole('dialog', { name: 'Add to the cast' });
    await expect(picker.getByRole('radiogroup', { name: 'Pictures of' }).getByRole('radio', { name: 'Movies' })).toBeChecked();
    await expect(picker.locator('button[aria-pressed]').first()).toBeVisible();
  } finally {
    for (const x of (await mine()).filter(x => !had.includes(x.id))) await request.delete(`/api/owned/movies/${x.id}`);
    await request.delete(`/api/x/movies/movies/${m.id}`);
  }
});
