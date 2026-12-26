// What can be done to images: select (like files), move between them, open the side panel, stars,
// delete, and their menu.
import { cardsChanged, cardsGone } from '../../api/cards';
import { together } from '../../api/together';
import { hopeful } from '../../api/hopeful';
import { similarEntries } from '../similar/similar';
import { moveOn, nextAfter } from '../../app/leave';
import { compareWith } from '../../store/session';
import { client, ok } from '../../api/client';
import { lookOnly, refresh } from '../../api/queries';
import type { Card } from '../../api/types';
import { ask, copy, copyPicture, isTouch, type MenuEntry, type MenuEvent, reading, showMenu, toast, toastError, working } from '../../ui';
import { count, isVideo, noun, num, plural, shortHash, stars, things } from '../../lib/format';
import { convertMenu } from '../convert/menu';
import { scenesEntry } from '../films/store';
import { mergeEntry } from '../merge/menu';
import { editEntry } from '../editor/menu';
import { applicable, applicableNow, applicableRead, applyEntries } from '../apply/applying';
import { known } from '../attributes/api';
import { imageEntries, jobEntries } from '../attributes/Edit';
import { queueEntries } from '../queue/moves';
import { session } from '../../store/session';
import { ui, type Filters } from '../../store/ui';
import { galleryItems, useGalleryPage } from './useGallery';
import { PASS } from './Stack';
import { settle } from '../../app/settle';
import { destroyImages } from '../../app/destroy';
import { openImage, openInpaint, openJob } from '../canvas/actions';
import { runEntry } from '../../app/entries';
import { taskActions, taskMenu } from '../preview/comfy';
import { cellBeyond, cellOf, line, neighbour, rect, scrollToCard } from './nav';

const indexOf = (id: number | null) => galleryItems().findIndex(x => x.id === id);

/** What the keys act on: the selection, or else the current card. */
export function targets(): Card[] {
  const { picked, current, detail } = session();
  // the side panel open on a card that is not in the selection: what is looked at is what is acted on, never the
  // selection behind it (Delete took the selected image while a video was shown)
  const shown = detail?.kind === 'current' && current != null && !picked.has(current);
  return galleryItems().filter(x => picked.size && !shown ? picked.has(x.id) : x.id === current);
}

/** Every card shown (this page). */
export const selectAll = () => session().set({ picked: new Set(galleryItems().map(x => x.id)) });
/** Every image the gallery lists, on every page (Select all N): this page's are selected at once, the others are
 *  read from the server only when something is done with them (pickedCards). */
export const selectEverything = () => session().set({ picked: new Set(galleryItems().map(x => x.id)), pickedAll: true, except: new Set() });
/** The selection changed by a few cards: one clicked with Ctrl, its Select button. With everything selected it stays
 *  so: the cards taken out are left out of "everything" on whatever page they are, and one put back is in it again. */
export function repick(picked: Set<number>, more: { anchor?: number | null } = {}) {
  const s = session();
  if (!s.pickedAll) return s.set({ ...more, picked });
  const except = new Set(s.except);
  for (const id of s.picked) if (!picked.has(id)) except.add(id);
  for (const id of picked) except.delete(id);
  s.set({ ...more, picked, pickedAll: true, except });
}
/** With everything selected, this page's cards are: all but the ones taken out. Kept so as the page changes (another
 *  page, an image that has just been made) without ending "everything". */
export function keepEverything(items: Card[]) {
  const s = session();
  if (!s.pickedAll) return;
  const want = items.filter(x => !s.except.has(x.id)).map(x => x.id);
  if (want.length !== s.picked.size || want.some(id => !s.picked.has(id))) s.set({ picked: new Set(want), pickedAll: true, except: s.except });
}

const BATCH = 1000;  // images read at a time, everything selected
let readAll: { key: string; cards: Promise<Card[]> } | null = null;

/** What an action takes: these cards of the page, or (everything selected, and these are in it) every image the
 *  gallery lists, read from the server a batch at a time the first time it is needed. */
export async function pickedCards(page: Card[]): Promise<Card[]> {
  const s = session();
  if (!s.pickedAll || !page.some(x => s.picked.has(x.id))) return page;
  const { query, total } = useGalleryPage.getState();
  if (!query) return page;
  const key = JSON.stringify([query, total]);
  if (readAll?.key !== key) readAll = { key, cards: readEvery(query, total) };
  return (await readAll.cards).filter(c => !s.except.has(c.id));  // all but the ones taken out
}

async function readEvery(query: Record<string, unknown>, total: number): Promise<Card[]> {
  const done = working(`Reading the ${count(total)} selected files…`);
  try {
    const out: Card[] = [];
    for (let at = 0; at < total; at += BATCH) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- the gallery's own query, as useImages sends it
      const r = await ok(client.GET('/api/images', { params: { query: { ...query, limit: BATCH, offset: at } as any } }));
      out.push(...r.items);
      if (r.items.length < BATCH) break;
    }
    return out;
  } catch (e) { readAll = null; throw e; }
  finally { done(); }
}

/** An action on the selection, everything selected included (read first). */
export const onPicked = (page: Card[], act: (cards: Card[]) => unknown) => () => { pickedCards(page).then(act, toastError); };
const ids = (items: Card[], ks: number[]) => ks.map(k => items[k]).filter(Boolean).map(x => x.id);

export function setCurrent(i: number) {
  const it = galleryItems()[i]; if (!it) return;
  session().set({ current: it.id });
  requestAnimationFrame(() => scrollToCard(i));
}

export function openDetail(i: number) {
  const it = galleryItems()[i]; if (!it) return;
  session().set({ current: it.id, detail: { kind: 'current' } });  // the panel shows the current card (a job's too: its image, not generated yet)
  requestAnimationFrame(() => scrollToCard(i));
}
export const detailOpen = () => session().detail !== null;
/** The side panel closed. A stack the arrows or a swipe opened on the way (not pinned by hand) closes with it: it was
 * only open for the walk, and left behind it would be one more thing for Back to close. */
export const closeDetail = () => { const s = session(); s.set({ detail: null, full: false, ...(s.stack?.passing ? { stack: null } : {}) }); };
/** The side panel's picture over the whole screen, or back in the panel; the panel opens on the current card first. */
export function toggleFull() {
  const s = session();
  if (!s.detail) { const i = galleryItems().findIndex(x => x.id === s.current); if (i < 0) return; openDetail(i); }
  s.set({ full: !s.full });
}

/** What Shift takes between two cards: the rectangle of cells, or everything in reading order (the selection bar's switch). */
const span = (a: number, b: number) => ui().shift === 'line' ? line(a, b) : rect(a, b);

/** One step of the arrows from cell to cell. A stack on the way opens over the gallery (not held: Stack.tsx), at
 * its first card or, reached from after it, its last. The arrows then walk through its cards, and past its end they
 * close it and go on to the next cell. A stack pinned by hand keeps the arrows in. True: the step was taken here
 * (or there is nowhere to go); false: a step between the cards shown, as walk does it. */
function step(dir: 'left' | 'right' | 'up' | 'down'): boolean {
  const s = session(), to = ahead(dir);
  if (to === 'first' || to === 'inside') return false;
  if (!to) {
    // the page's edge: → past its last card goes on to the next page's first, ← before its first to the page before's
    // last (useGallery lands there once that page is read). A stack pinned by hand keeps the arrows in
    const { page, pages } = useGalleryPage.getState(), on = dir === 'right' ? page + 1 : dir === 'left' ? page - 1 : -1;
    if ((!s.stack || s.stack.passing) && on >= 0 && on < pages && atEdge(dir)) {
      if (s.stack) s.set({ stack: null });
      useGalleryPage.setState({ page: on, land: dir === 'right' ? 'first' : 'last' });
    }
    return true;
  }
  if (to.stack) to.stack.dispatchEvent(new CustomEvent(PASS));  // the stack opens itself: it knows what it is made of
  else if (s.stack) s.set({ stack: null });
  session().set({ current: to.it.id, anchor: null, picked: new Set() });
  requestAnimationFrame(() => scrollToCard(indexOf(to.it.id)));
  return true;
}

/** The current card is the page's last (→) or first (←): nothing lies beyond it on this page. */
function atEdge(dir: 'left' | 'right' | 'up' | 'down'): boolean {
  const page = useGalleryPage.getState().items, i = page.findIndex(x => x.id === session().current);
  return i >= 0 && (dir === 'right' ? page.slice(i + 1).every(x => inCell(i, page.indexOf(x))) : page.slice(0, i).every(x => inCell(i, page.indexOf(x))));
}
/** Two cards of one cell (a stack's): the cell's own edge is the page's. */
const inCell = (i: number, j: number) => cellOf(i).includes(j);

/** Where a step of the arrows leads: a card (stack: its stack's element, when it is in one that has to open);
 * 'inside': the next card among those shown (an open stack's, walk's own step); 'first': no card is current yet;
 * null: nowhere (the page's edge, or the end of a stack pinned by hand). */
function ahead(dir: 'left' | 'right' | 'up' | 'down'): { it: Card; stack?: HTMLElement } | 'inside' | 'first' | null {
  const s = session(), page = useGalleryPage.getState().items, i = indexOf(s.current);
  if (i < 0) return 'first';
  if (s.stack) {
    if (neighbour(i, dir) !== i) return 'inside';
    if (!s.stack.passing) return null;
  }
  const to = cellBeyond(page.findIndex(x => x.id === s.current), dir, !!s.stack);
  if (!to) return null;
  const forward = dir === 'right' || dir === 'down', many = to.cards.length > 1;
  const it = page[many && !forward ? to.cards[to.cards.length - 1] : to.cards[0]];
  return it ? { it, stack: many ? to.cell : undefined } : null;
}

/** The card a step of the arrows (or a swipe) would show next, without taking the step: for what shows it ahead. */
export function peek(dir: 'left' | 'right'): Card | null {
  const to = ahead(dir), items = galleryItems(), i = indexOf(session().current);
  if (to === 'inside') return items[neighbour(i, dir)] ?? null;
  return to && to !== 'first' ? to.it : null;
}

/** Arrows: the next card; Shift+arrows: grow or shrink the selection from where it started (a rectangle of the
 * grid). The side panel, if open, follows. */
export function walk(dir: 'left' | 'right' | 'up' | 'down', extend: boolean) {
  if (!extend && step(dir)) return;
  const s = session(), items = galleryItems(), i = indexOf(s.current), j = neighbour(i, dir);
  if (j < 0 || j === i) return;
  if (extend) {
    const anchor = s.anchor != null && items[s.anchor] ? s.anchor : i < 0 ? j : i;
    s.set({ anchor, picked: new Set(ids(items, span(anchor, j))) });
  } else s.set({ anchor: j, picked: new Set() });
  setCurrent(j);
}

/** A click on card i opens its side panel. With Ctrl or Shift it selects instead, like a file manager: Ctrl adds or
 * removes the card's cell; Shift selects the rectangle of cells from where the selection started to here (Ctrl+Shift:
 * adds it). A cell with several images (a stack) is picked whole. Without those keys, selecting is the card's own
 * Select button (selectCard), or Select mode on a touch screen. */
export function clickCard(i: number, e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean; detail: number }) {
  const s = session(), items = galleryItems(), it = items[i];
  if (!it || e.detail > 1) return;  // the second click of a double click is not a click: the double click is its own thing
  if (s.selecting) e = { ...e, ctrlKey: true, shiftKey: false };  // Select mode (a phone): a tap picks, like Ctrl+click
  const add = e.ctrlKey || e.metaKey, cell = ids(items, cellOf(i));
  if (e.shiftKey && s.anchor != null) {
    setCurrent(i);
    const picked = add ? new Set(s.picked) : new Set<number>();
    ids(items, span(s.anchor, i)).forEach(id => picked.add(id));
    return s.set({ picked });
  }
  if (add || e.shiftKey) {
    setCurrent(i);
    const picked = new Set(s.picked), had = cell.every(id => picked.has(id));
    cell.forEach(id => had ? picked.delete(id) : picked.add(id));
    return repick(picked, { anchor: i });
  }
  s.set({ anchor: i });  // the selection stays as it is: opening an image is not picking it
  openDetail(i);
}

/** The card's Select button: its cell added to the selection, or taken out of it. With Shift, the cells from where
 * the selection started to here are added. */
export const selectCard = (i: number, e: { shiftKey: boolean }) => clickCard(i, { shiftKey: e.shiftKey, ctrlKey: true, metaKey: false, detail: 1 });

/** A click in the gallery that is on no card: nothing is selected any more. */
export const clickOutside = () => session().set({ detail: null, anchor: null, ...(session().picked.size ? { picked: new Set() } : {}) });

/** A double click on a card: its side panel, as a click (the first click of the two opened it already). */
export const doubleClickCard = (i: number) => openDetail(i);

/** New task from a card, or from several (it: the one acted on). An image being made is its job: New task from that
 *  job, as from the live preview; picked with images, it is one more of the batch. */
export function newTask(it: Card, all: Card[] = [it], workflow?: string) {
  const jobs = all.flatMap(x => x.making ? [x.making] : []), made = all.filter(x => !x.making && (x.has_meta || workflow));  // a template takes any picture
  const wf = workflow ? { workflow } : {};
  if (made.length) {
    const lead = made.includes(it) ? it : made[0];
    return session().set({ gen: made.length > 1 || jobs.length ? { image: lead.id, images: made.map(x => x.id), ...(jobs.length ? { tasks: jobs } : {}), ...wf } : { image: lead.id, ...wf } });
  }
  if (jobs.length) session().set({ gen: jobs.length > 1 ? { task: it.making ?? jobs[0], tasks: jobs } : { task: jobs[0] } });
}

// ------------------------------------------------ stars
// Stars, deleting and restoring are shown at once and then made (api/hopeful.ts): if the server refuses, the cards
// are put back as they were and the reason is said.

/** Stars for some images; the same stars again take them off. */
export async function rateItems(all: Card[], n: number) {
  if (!all.length) return;
  const to = all.every(x => x.stars === n) ? 0 : n, ids = all.map(x => x.id);  // a job's card is rated like any image: it is one, not generated yet
  if (ids.length > 1) toast(to ? `${stars(to)} · ${things(all)}` : `Stars off · ${things(all)}`);
  try { await hopeful(cardsChanged(ids, { stars: to }), () => ok(client.POST('/api/images/rate', { body: { ids, stars: to } }))); } catch (e) { return toastError(e); }
  await settle(ids);
}
export const rate = (n: number) => onPicked(targets(), all => rateItems(all, n))();

// ------------------------------------------------ delete
/** The gallery shows the trash alone (Trashed on, Kept off). */
export const trashOnly = (p = ui().p) => p.trashed === '1' && p.kept === '0';
/** The images are in the trash (the trash alone shown, or trashed ones among the rest): restored or deleted for good. */
export const inTrash = (its: Card[]) => trashOnly() || (its.length > 0 && its.every(x => !!x.trashed));
/** Trashed images are listed: one sent to the trash stays, marked. */
const trashShown = () => ui().p.trashed === '1';

const toTrash = together(
  (its: Card[]) => ok(client.POST('/api/images/delete', { body: { items: its.map(x => ({ id: x.id, v: x.v })) } })),  // the server checks each file is still the version shown here
  (its, r) => toast(`${things(its, r.trashed)} moved to the trash.${r.changed ? ` ${r.changed} kept because the file changed.` : ''}${r.read_only ? ` ${r.read_only} kept because the file is read-only.` : ''}`));
const fromTrash = together((its: Card[]) => ok(client.POST('/api/images/restore', { body: { ids: its.map(x => x.id) } })),
  (its, r) => toast(`${things(its, r.restored)} restored.${r.gone ? ` ${r.gone} no longer in the trash.` : ''}`));

/** Images to the trash; or deleted, not kept there (forGood, and always for images that are in the trash already). */
export async function deleteImages(all: Card[], forGood = false) {
  const jobs = all.filter(x => x.making), made = all.filter(x => !x.making);  // an image not generated yet has no file: its job is cancelled
  if (jobs.length) await cancelJobs(jobs);
  if (!made.length) return;
  if (forGood || inTrash(made)) return destroyImages(made);
  const its = made.filter(x => !x.trashed);  // with others: those in the trash already stay there
  const n = things(its);
  if (!its.length || !await ask({ title: `Move ${n} to the trash?`, message: `The ${its.length > 1 ? n : noun(its)} will be moved to the trash.`, action: 'Move to trash', danger: true })) return;
  const ids = its.map(x => x.id), was = { picked: session().picked, current: session().current, detail: session().detail };
  moveOn(nextAfter(ids));
  try {
    await hopeful(trashShown() ? cardsChanged(ids, { trashed: Date.now() / 1000 }) : cardsGone(ids), () => toTrash(its));
  } catch (e) { session().set(was); toastError(e); }
  refresh.images();
}

/** The jobs of cards not generated yet cancelled (Delete on queued cards): taken out of the queue, or stopped. */
async function cancelJobs(cards: Card[]) {
  const n = `${plural(cards.length, 'job')}`;
  if (!await ask({ title: `Cancel ${n}?`, message: cards.length === 1 ? 'The job will be cancelled.' : `The ${cards.length} jobs will be cancelled.`,
    action: `Cancel ${n}`, danger: true, cancel: 'Keep' })) return;
  const ids = cards.map(x => x.id), was = { picked: session().picked, current: session().current, detail: session().detail };
  moveOn(nextAfter(ids));
  try {
    const r = await hopeful(cardsGone(ids), () => ok(client.POST('/api/queue/cancel', { body: { ids: cards.map(x => x.making!) } })));
    toast(`${plural(r.cancelled, 'job')} cancelled.`);
  } catch (e) { session().set(was); toastError(e); }
  refresh.queue(); refresh.images();
}

/** Trashed images back in the gallery (the file to where it was). */
export async function restoreImages(its: Card[]) {
  const ids = its.map(x => x.id), only = ui().p.kept === '0', was = { picked: session().picked, current: session().current, detail: session().detail };
  moveOn(only ? nextAfter(ids) : undefined);  // shown with the others: it stays where it is
  try {
    await hopeful(only ? cardsGone(ids) : cardsChanged(ids, { trashed: null }), () => fromTrash(its));
  } catch (e) { session().set(was); toastError(e); }
  refresh.images();
}

// ------------------------------------------------ filters from an image
/** The picked values and the search; clearing them all also clears the values that narrow by themselves (days, seed ranges). */
export function setFilters(f: Filters, q = ui().q) {
  const all = !Object.keys(f).length && !q, p = { ...ui().p };
  if (all) for (const x of known().flatMap(a => a.params)) if (x.narrows) delete p[x.name];
  ui().set({ f, q, p });
}
const only = (f: Filters) => () => setFilters({ ...ui().f, ...f });

/** Values added to what the gallery filters pick (nothing taken away), said in a toast so a click by chance or
 *  curiosity is understood. */
export function addToFilters(key: string, label: string, values: string[]) {
  const had = ui().f[key] ?? [], add = values.filter(v => !had.some(h => h.toLowerCase() === v.toLowerCase()));
  const named = values.join(', ');
  if (!add.length) return toast(`The ${label} filter already includes ${named}.`);
  setFilters({ ...ui().f, [key]: [...had, ...add] });
  toast(`${named} added to the ${label} filter.`);
}

/** What enhancing offers for a file, and what extending does (a video): the image menu's Enhance and Extend, and the
 *  New task button's choices for an uploaded file (features/create). A picture whose making is known has its own steps
 *  too (Face, Hands...); any picture has the templates that work on one. */
export function workOn(it: Card, sel: Card[]): { extend: MenuEntry[]; enhance: MenuEntry[] } {
  if (it.making || lookOnly()) return { extend: [], enhance: [] };
  const video = isVideo(it.path), many = sel.length > 1 && sel.some(x => x.id === it.id);
  const applied = applyEntries(applicableNow(), it, sel, video ? it.extended_from ?? undefined : undefined);  // templates that work on it
  if (video || !(it.has_meta && it.prompt_hash)) return applied;
  const step = (kind: 'all' | 'face' | 'hands' | 'people' | 'textures' | 'upscale', label: string): MenuEntry => ({
    id: `image.enhance.${kind}`, label, title: 'Ctrl+click: queue now · Shift+click: at the top',
    run: ev => session().set({ enhance: { kind, it, sel, now: ev.shiftKey ? 'top' : ev.ctrlKey || ev.metaKey ? 'end' : null } }),
  });
  return { extend: [], enhance: [
    step('face', 'Face...'), step('hands', 'Hands...'), step('people', 'People...'), step('textures', 'Textures...'), step('upscale', 'Upscale...'), '-',
    step('all', 'Everything...'),
    ...(many ? [] : ['-' as const, { id: 'image.inpaint', label: 'Inpaint...', title: 'Opens in the canvas', run: () => void openInpaint(it.id) }]),
    ...(applied.enhance.length ? ['-' as const, ...applied.enhance] : [])] };
}

/** An image's menu (a card's, or the side panel image's): it, and sel for what acts on several. The groups
 * (Enhance, Show only, Prompt) open beside it, so the menu itself stays short. */
/** more: Shift or Ctrl was held when the menu was asked for. Delete is offered too, under Move to trash; on a touch
 * screen always, as it has no Shift. */
/** An image's menu, built at once from what the page has: the card, and the templates (asked for as the page
 * loads). It never waits on the server to open. */
export const imageMenu = (it: Card, picked: Card[], x: number, y: number, more = false) => showMenu(x, y, actionsFor(it, picked, more));

/** What can be done with an image: its menu's entries. One with an id is a command too (commands.ts). */
function actionsFor(it: Card, picked: Card[], more: boolean): MenuEntry[] {
  const all = picked, sel = picked.filter(c => !c.making);  // New task takes an image being made too (its job); the rest act on files
  const ids = sel.map(s => s.id), n = ids.length, many = n > 1 && ids.includes(it.id), E: MenuEntry[] = [];
  const look = lookOnly();  // root in another user's own space: nothing here that changes it, except deleting
  const video = isVideo(it.path);
  const applied = workOn(it, sel);
  // the templates not read yet (the page just opened): the entries are there, and fill in while the menu is open
  const wait = !look && !it.making && !applicableRead(), what = (w: 'extend' | 'enhance', label: string): MenuEntry[] =>
    wait ? [reading(`image.${w}`, label, applicable().then(() => workOn(it, sel)[w]))] : applied[w].length ? [{ id: `image.${w}`, label, sub: applied[w] }] : [];
  const files = many ? `${n} ${video ? 'videos' : 'images'}` : '', enhance = `Enhance ${files}`.trim();
  if (video) {
    const both = [...what('extend', `Extend ${files}`.trim()), ...what('enhance', enhance)];  // (a picture's steps don't apply)
    if (both.length) E.push(...both, '-');
  }
  const toVideo = look ? null : convertMenu(it, all);  // any picture, made here or not
  // a picture nothing is known about (a scanned photograph): the templates that work on any picture
  if (!video && !(it.has_meta && it.prompt_hash)) E.push(...what('enhance', enhance));
  if (toVideo && !(it.has_meta && it.prompt_hash)) E.push(toVideo, '-');
  if (it.has_meta && it.prompt_hash) {
    const cat = it.prompt_alias?.includes('/') ? it.prompt_alias.split('/')[0] : null;
    const forAll = all.length > 1 && all.includes(it);
    if (!look) E.push({ id: 'image.new_task', label: forAll ? `New task for ${things(all)}...` : 'New task...', run: () => newTask(it, forAll ? all : [it]) },
      ...(video ? [] : [{ id: 'image.enhance', label: enhance, sub: applied.enhance }]),
      ...(toVideo ? [toVideo] : []),
      '-');
    E.push(
      { id: 'image.only', label: 'Show only', sub: [
        ...(cat ? [{ id: 'image.only.category', label: `Category “${cat}”`, run: only({ prompt: ['cat:' + cat] }) }] : []),
        ...(it.prompt_alias ? [{ id: 'image.only.group', label: `Prompt group “${it.prompt_alias}”`, run: only({ prompt: ['alias:' + it.prompt_alias] }) }] : []),
        { id: 'image.only.prompt', label: `${it.prompt_alias ? 'Exact prompt' : 'Prompt'} #${it.prompt_hash.slice(0, 8)}`, run: only({ prompt: [it.prompt_hash] }) }, '-',
        { id: 'image.only.model', label: `Model ${it.model_alias || it.model}`, run: only({ model: [String(it.model)] }) },
        ...(it.loras.length ? it.loras.map(l => ({ id: 'image.only.lora', label: `LoRA ${l.alias || l.name}`, run: only({ lora: [l.name] }) })) : [{ id: 'image.only.lora', label: 'No LoRA', run: only({ lora: ['(none)'] }) }]),
        { id: 'image.only.seed', label: `Seed ${it.seed}`, run: only({ seed: [String(it.seed)] }) },
        { id: 'image.only.steps', label: `CFG ${num(it.cfg)} · steps ${it.steps}`, run: only({ cfg: [String(it.cfg)], steps: [String(it.steps)] }) },
        { id: 'image.only.sampler', label: `Sampler ${it.sampler} | ${it.scheduler}`, run: only({ sampler: [String(it.sampler)], scheduler: [String(it.scheduler)] }) }, '-',
        { id: 'gallery.clear_filters', label: 'Clear all filters', run: () => setFilters({}, '') }] },
      { id: 'image.prompt', label: 'Prompt', sub: [
        { id: 'image.copy_hash', label: 'Copy hash', run: () => copy(shortHash(it.prompt_hash), 'Hash') },
        { id: 'image.copy_prompt', label: 'Copy positive prompt', run: async () => copy((await ok(client.GET('/api/images/{iid}', { params: { path: { iid: it.id } } }))).positive || '', 'Prompt') },
        { id: 'image.copy_seed', label: 'Copy seed', run: () => copy(it.seed, 'Seed') }] },
      '-');
  }
  const other = n === 2 && ids.includes(it.id) ? sel.find(x => x.id !== it.id)! : null;
  if (!look) E.push({ id: 'image.inspect', label: many ? `Inspect ${things(sel)}...` : 'Inspect...', title: 'Look for flaws', run: () => session().set({ inspect: { it, sel } }) });
  const merging = mergeEntry(it, sel);
  if (merging) E.push(merging);
  const film = look || many ? null : scenesEntry(it);
  if (film) E.push(film);
  const editing = look ? null : editEntry(it, sel);
  if (editing) E.push(editing);
  // comparing is of pictures (a slider between two, their differences): a video has no one picture to lay over another
  if (!isVideo(it.path) && !(other && isVideo(other.path))) E.push(other ? { id: 'image.compare', label: 'Compare these 2', run: () => compareWith(it, other) }
    : { id: 'image.compare', label: 'Compare with...', title: 'Choose the second image', run: () => compareWith(it) });
  E.push(
    ...(it.making ? [] : similarEntries(it.id)),  // by how it looks: any image that has a picture, whatever is known of how it was made
    '-');
  if (!look) E.push(...imageEntries(many ? sel : [it]), '-');
  E.push({ id: 'gallery.select_all', label: 'Select all', run: selectAll }, '-',
    ...(it.making ? [{ id: 'image.canvas', label: 'Open in canvas', run: () => openJob(it.making!) }]  // being made: its job, followed as it runs
      : it.has_meta ? [{ id: 'image.canvas', label: 'Open in canvas', run: () => openImage(it.id) }] : []),
    { id: 'image.open_file', label: 'Open full size', run: () => window.open(it.file, '_blank', 'noopener') },
    ...(video || it.making ? [] : [{ id: 'image.copy_image', label: 'Copy image', run: () => void copyPicture(it.file) }]),
    { id: 'image.copy_path', label: 'Copy file path', run: async () => copy((await ok(client.GET('/api/images/{iid}', { params: { path: { iid: it.id } } }))).full_path, 'Path') },
    '-',
    ...(inTrash(sel) ? [{ id: 'image.restore', label: n > 1 ? `Restore ${things(sel)}` : `Restore ${noun(sel)}`, run: () => restoreImages(sel) }]
      : [{ id: 'image.trash', label: n > 1 ? `Move ${things(sel)} to trash...` : 'Move to trash...', danger: true, run: (e: MenuEvent) => deleteImages(sel, e.shiftKey) }]),  // Shift held on it: deleted, as in a file manager
    ...(more || isTouch() || inTrash(sel) ? [{ id: 'image.delete', label: n > 1 ? `Delete ${things(sel)}...` : 'Delete...', danger: true, run: () => deleteImages(sel, true) }] : []));
  return E;
}

/** The menu of several cards not generated yet: what the queue's menu does for several jobs. */
function jobsActions(it: Card, cards: Card[]): MenuEntry[] {
  const ids = cards.map(c => c.making!), n = `${ids.length} jobs`;
  return [{ id: 'image.new_task', label: `New task for ${n}...`, run: () => session().set({ gen: { task: it.making!, tasks: ids } }) },
    ...queueEntries(ids), ...jobEntries(ids), '-',
    { id: 'image.trash', label: `Cancel ${n}...`, danger: true, run: () => cancelJobs(cards) }];
}

/** Right-click on card i: an unselected card is selected alone first. */
export function cardMenu(i: number, x: number, y: number, more = false) {
  const s = session(), items = galleryItems(), it = items[i];
  if (!it) return;
  if (it.making) {  // not generated yet: its job's menu; selected with other such cards, for all their jobs
    const jobs = s.picked.has(it.id) ? items.filter(c => c.making && s.picked.has(c.id)) : [it];
    return jobs.length > 1 ? showMenu(x, y, jobsActions(it, jobs)) : taskMenu(it.making, x, y);
  }
  if (!s.picked.has(it.id)) s.set({ picked: new Set([it.id]), anchor: i });
  const picked = session().picked;
  onPicked(items.filter(c => picked.has(c.id)), all => imageMenu(it, all, x, y, more))();  // everything selected: once read
}

/** One of the menu's actions by its keys, on what they act on (targets): the current card, or the selection. A submenu
 *  opens over the card. */
export function runImageAction(id: string): boolean {
  const on = targets(), it = on.find(x => x.id === session().current) ?? on[0];
  if (!it) return false;
  const at = () => {
    const r = document.querySelector(`[data-gallery] [data-i="${indexOf(it.id)}"]`)?.getBoundingClientRect(), seen = r && r.bottom > 0 && r.top < innerHeight && !session().detail;
    return seen ? { x: r.left + r.width / 3, y: Math.max(60, r.top + r.height / 4) } : { x: innerWidth / 3, y: innerHeight / 4 };
  };
  // these take images and ones still being made together: a selection of both is one new task, and one question
  const both: Record<string, (all: Card[]) => unknown> = { 'image.new_task': all => newTask(it, all), 'image.trash': all => deleteImages(all), 'image.delete': all => deleteImages(all, true) };
  if (both[id] && !lookOnly()) { onPicked(on, both[id])(); return true; }
  const jobs = on.filter(x => x.making);
  if (it.making) void runEntry(jobs.length > 1 ? jobsActions(it, jobs) : taskActions(it.making), id, at);
  else onPicked(on, all => runEntry(actionsFor(it, all, true), id, at))();
  return true;
}
