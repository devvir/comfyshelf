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
    // a scene of two shots, by name; the model reads what the names stand for, and when each shot starts
    await page.getByRole('button', { name: 'Add a scene by hand' }).click();
    const one = page.locator('[data-scene="1"]');
    await one.getByLabel('Scene 1, shot 1').fill('Wide shot. Paula looks at George.');
    await one.getByRole('button', { name: 'Add shot' }).click();
    await one.getByLabel('Scene 1, shot 2').fill('Close-up of George.');
    await one.getByLabel('Length of shot 1 of scene 1').fill('4');
    await one.getByRole('button', { name: 'What the model reads' }).click();
    await expect(one.locator('[data-reads]')).toHaveText('Wide shot. The woman in picture 1 looks at the man in picture 2. At 4 seconds the camera cuts to another shot. Close-up of the man in picture 2. No background music.');
    await expect(one.getByRole('img', { name: 'Paula' })).toBeVisible();
    // somebody given another name is called so in the whole script
    await cast.nth(1).getByLabel('Name', { exact: true }).fill('Jorge');
    await cast.nth(1).getByLabel('Name', { exact: true }).press('Enter');
    await expect(one.getByLabel('Scene 1, shot 2')).toHaveValue('Close-up of Jorge.');
    // a scene that names nobody says so, and is not queued
    await page.getByRole('button', { name: 'Add scene' }).click();
    const two = page.locator('[data-scene="2"]');
    await two.getByLabel('Scene 2, shot 1').fill('Rain on the street.');
    await expect(two).toContainText('Scene 2 names nobody with a picture.');
    await two.getByLabel('Scene 2, shot 1').fill('Paula walks away.');
    await expect(two).not.toContainText('names nobody');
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
    const now = await (await request.get(`/api/x/movies/movies/${m.id}`)).json();
    await request.put(`/api/x/movies/movies/${m.id}`, { data: { ...now, story: 'Paula leaves.' } });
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
    await page.route(/\/api\/x\/movies\/videos$/, r => r.fulfill({ json: { [video.id]: m.id } }));
    await page.goto('/#tab=gallery');
    const menu = async () => { await page.keyboard.press('Escape'); await page.locator('[data-gallery] [data-i="0"]').click({ button: 'right' }); return page.getByRole('menuitem', { name: 'Open its movie' }); };
    await expect(async () => { await expect(await menu()).toBeVisible({ timeout: 500 }); }).toPass();
    await page.getByRole('menuitem', { name: 'Open its movie' }).click();
    await page.getByRole('button', { name: "Scene 1's video" }).click();
    await expect(page.getByRole('complementary', { name: 'Details' })).toContainText('Full graph');
    await expect(page.locator('[data-scene="1"]')).toBeVisible();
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
    await page.getByRole('button', { name: 'Add from pictures...' }).click();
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

test('a language model server writes the scenes: its words are shown as they come, it can be stopped, and what it wrote is the script', async ({ page, request }) => {
  let answer: ServerResponse | null = null;  // written by the test, a line at a time
  const say = (content: string) => answer!.write(JSON.stringify({ message: { content } }) + '\n');
  const server = createServer((q, r) => {
    if (q.url === '/api/tags') { r.end(JSON.stringify({ models: [{ name: 'gemma4:latest' }] })); return; }
    q.resume(); r.writeHead(200); r.flushHeaders(); answer = r;
  });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  const url = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
  await request.put('/api/prefs', { data: { key: 'comfy.writing.server', value: url } });
  const m = await (await request.post('/api/x/movies/movies', { data: { title: 'Soap' } })).json();
  try {
    await page.goto(`/#tab=movies%2F${m.id}`);
    const write = page.getByRole('button', { name: 'Write the scenes' }), box = async () => (await write.boundingBox())!.y;
    await page.getByLabel('Story', { exact: true }).fill('Two teachers cross in the hallway.');
    const models = page.getByLabel('Language model', { exact: true }).first();  // (there with more than one: other tests may have put one here)
    await expect(write).toBeEnabled();
    if (await models.count()) { await models.click(); await page.getByRole('option', { name: 'gemma4' }).click(); }
    await expect(page.getByText('Download the missing model')).toHaveCount(0);  // the server's is one to write with
    const at = await box();
    await write.click();
    await expect.poll(() => !!answer).toBe(true);
    say('SCENE: a school hallway\n');
    await expect(page.locator('[data-written]')).toContainText('SCENE: a school hallway');
    expect(await box()).toBe(at);  // the words take their room from the story, not from what is below
    await page.waitForTimeout(800); say('SHOT 4s: Wide shot. Ana ');
    await expect(page.locator('[data-written]')).toContainText('Wide shot. Ana');
    await page.getByRole('button', { name: 'Stop' }).click();
    await expect(page.locator('[data-written]')).toHaveCount(0);
    await expect(page.locator('[data-scene]')).toHaveCount(0);
    say('x');  // (the connection is let go of at its next word)
    answer = null;
    await write.click();
    await expect.poll(() => !!answer).toBe(true);
    say('SCENE: a school hallway\nSHOT 4s: Wide shot. Ana and Luis cross.\nSHOT 3s: Close-up of Ana. Ana says: "Late again."\n');
    answer!.end();
    await expect(page.getByLabel('Scene 1, shot 2')).toHaveValue('Close-up of Ana. Ana says: "Late again."');
    await expect(page.locator('[data-written]')).toHaveCount(0);
  } finally {
    await request.put('/api/prefs', { data: { key: 'comfy.writing.server', value: null } });
    await request.delete(`/api/x/movies/movies/${m.id}`);
    server.closeAllConnections(); server.close();
  }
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
