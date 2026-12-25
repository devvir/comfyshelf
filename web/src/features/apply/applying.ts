// The Enhance menu's templates: those that work on a picture or a video (Extend, Slower, Smoother motion, Upscale 2×
// for a video). A click opens a window with the settings on the template's box (Apply.tsx), for this file or each
// file chosen; Ctrl or Shift+click queues it as it is. Which templates: their extra.shelf (app/templates.py).
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import type { Applicable, Card } from '../../api/types';
import { isVideo, plural } from '../../lib/format';
import { autoOpenPreview } from '../../store/session';
import { create } from 'zustand';
import { toast, toastError, type MenuEntry, type MenuEvent, type Seeds } from '../../ui';
import { customNow } from '../convert/menu';
import { undoExtension } from '../artifacts/artifacts';

const KEY = ['applying'];

/** The window's request: the template, and the files it is for (the first one is the card asked on). artifact: one of
 * the card's artifacts instead (an earlier version of a video); retry: the card is a try, made again from it. */
export interface ApplyRequest { path: string; menu: string; it: Card; ids: number[]; artifact?: number; retry?: boolean; opened?: number;
  /** One result from several pictures (a template with together): the pictures, and how the template names each. */
  together?: { pictures: { id: number; thumb: string | null }[]; names: string[] } }
export const useApply = create<{ req: ApplyRequest | null }>()(() => ({ req: null }));

/** The templates, asked once and kept: the menu reads them as it opens. */
/** The templates as the page has them (asked for as it loads: listeners.ts), for a menu built at once; none yet:
 * asked for now, for the next menu. */
export function applicableNow(): Applicable[] {
  const have = queryClient.getQueryData<Applicable[]>(KEY);
  if (!have) void applicable();
  return have ?? [];
}

/** The templates have been read: what applicableNow gives is all there is. */
export const applicableRead = () => queryClient.getQueryData(KEY) !== undefined;

export async function applicable(): Promise<Applicable[]> {
  try {
    // kept while the page is open (gcTime): a menu reads it with nothing else watching it, so the cache's usual
    // five minutes would drop it and the next menu would open without Enhance
    return await queryClient.ensureQueryData({ queryKey: KEY, staleTime: 600_000, gcTime: Infinity, queryFn: () => ok(client.GET('/api/apply')) });
  } catch { return []; }
}

/** The settings on a template's box for a file, and the files it needs that the engine lacks. */
export const settingsOf = (req: ApplyRequest) => ok(client.GET('/api/apply/{iid}/settings', {
  params: { path: { iid: req.it.id }, query: { path: req.path, artifact: req.artifact, retry: req.retry } } }));

/** The window opens for this request. */
export const openApply = (req: ApplyRequest) => useApply.setState({ req: { ...req, opened: Date.now() } });

/** Ctrl or Shift+click: queued at once, unless the engine lacks a file (the window offers it) or a point must be clicked. */
async function quick(req: ApplyRequest, front: boolean) {
  const s = await settingsOf(req);
  if (s.missing.length || s.settings.some(x => x.points)) openApply(req);  // a file it lacks, or a point to click first
  else await queue(req, front);
}

/** seeds: New task's choice; by default one random seed for each file. */
/** keep: the files it is applied to stay in the gallery too (the result's artifacts either way). */
export async function queue(req: ApplyRequest, front: boolean, values: Record<string, unknown> = {}, seeds: Seeds = { mode: 'random', count: 1, spec: '' },
  keep = false) {
  const { path, menu, ids, artifact, retry } = req;
  const r = await ok(client.POST('/api/apply', { body: { path, image_ids: ids, artifact, retry: !!retry, front, values, seeds, keep_original: keep } }));
  toast(`${plural(r.sent, `${menu} job`)} queued${front ? ' at the top' : ''}.${r.skipped ? ` ${plural(r.skipped, 'file was', 'files were')} skipped.` : ''}`);
  if (r.sent) { autoOpenPreview(); refresh.queue(); }
}

const go = (req: ApplyRequest) => (ev: MenuEvent) => {
  if (ev.shiftKey || ev.ctrlKey || ev.metaKey) quick(req, ev.shiftKey).catch(toastError);
  else openApply(req);
};
/** A template's entry, as a command. */
export const idOf = (path: string) => `image.apply.${path}`;
const QUICK = 'Ctrl+click: queue now · Shift+click: at the top';

/** Every way to extend a video, each under its model's family: the templates made for it, then the workflows that make
 * a video from a picture (starting from the video's last frame), and the user's own. First of all, the family the
 * video was made with: its look, and its sound, go on. artifact: extended from an earlier version of the video. */
export function extendEntries(list: Applicable[], it: Card, ids: number[], artifact?: number): MenuEntry[] {
  const entry = (t: Applicable, label: string): MenuEntry => ({ id: idOf(t.path), label: `${label}...`, title: QUICK, run: go({ path: t.path, menu: t.menu, it, ids, artifact }) });
  const ways = list.filter(t => t.keeps_source), families = [...new Map(ways.filter(t => t.family).map(t => [t.family!, t.family_label ?? t.family!]))];
  const family = ([key, label]: [string, string]): MenuEntry => {
    const of = ways.filter(t => t.family === key);
    return of.length === 1 ? entry(of[0], label) : { label, sub: of.map(t => entry(t, t.label ?? t.menu)) };
  };
  const own = families.filter(([k]) => k === it.family), rest = families.filter(f => !own.includes(f)).sort((a, b) => a[1].localeCompare(b[1]));
  const custom = customWays(), none = ways.filter(t => !t.family);  // (a template of yours whose models are of no one family)
  return [...own.map(family), ...(own.length && rest.length ? ['-' as const] : []), ...rest.map(family), ...none.map(t => entry(t, t.menu)),
    ...(custom.length ? [{ label: 'Custom', sub: custom.map(t => entry(t, t.label!)) }] : [])];
}

/** The user's saved workflows, as ways to extend a video. */
export const customWays = () => customNow().map(w => ({ path: `extend:${w.key}`, menu: `Extend: ${w.label}`, label: w.label, applies_to: 'videos', keeps_source: true }) as Applicable);

/** The way a video's last extension was made, to try again; one that no longer says: those made for extending. */
function extendedWith(ways: Applicable[], it: Card): Applicable[] {
  const made = it.applied_with ? [...ways, ...customWays()].filter(t => t.menu === it.applied_with).slice(0, 1) : [];
  return made.length ? made : ways.filter(t => !t.path.startsWith('extend:'));
}

/** One video from all the pictures chosen: the templates that take that many. One that takes any number up to a limit
 * is there past it too, saying so. */
export function togetherEntries(pictures: Card[]): MenuEntry[] {
  const n = pictures.length;
  return applicableNow().flatMap((t): MenuEntry[] => {
    const both = t.together;
    if (!both || n < both.min || (both.min === both.max && n > both.max)) return [];
    const over = n > both.max;
    return [{ id: idOf(t.path), label: `${t.menu}...`, disabled: over, title: over ? `Up to ${both.max} pictures` : undefined, run: () => openApply({ path: t.path, menu: t.menu, it: pictures[0], ids: pictures.map(p => p.id),
      together: { pictures: pictures.map(p => ({ id: p.id, thumb: p.thumb })), names: both.names ?? [] } }) }];
  });
}

/** The menu's entries for this card (and the others chosen with it, of the same kind), in two groups: extend, the
 * templates that make a video longer (with Retry extension and Undo extension after them, when the card has a version
 * before its last extension: before), and enhance, the rest, with Retry after them for a file one of them made. */
export function applyEntries(list: Applicable[], it: Card, sel: Card[], before?: number): { extend: MenuEntry[]; enhance: MenuEntry[] } {
  const kind = isVideo(it.path) ? 'videos' : 'images';
  const same = sel.filter(c => isVideo(c.path) === (kind === 'videos')).map(c => c.id), many = same.length > 1 && same.includes(it.id);
  const ids = many ? [it.id, ...same.filter(x => x !== it.id)] : [it.id];
  const mine = list.filter(t => t.applies_to === kind && !t.together);  // (those for several pictures together: Convert to video)
  const extend = before != null && !many ? extendedWith(mine.filter(t => t.keeps_source), it) : [];
  const entry = (t: Applicable): MenuEntry => ({ id: idOf(t.path), label: `${t.menu}...`, title: QUICK, run: go({ path: t.path, menu: t.menu, it, ids }) });
  const longer = mine.filter(t => t.keeps_source);
  const again: MenuEntry[] = extend.length ? ['-',
    ...extend.map((t): MenuEntry => ({ id: 'image.retry_extension', label: extend.length > 1 ? `Retry extension: ${t.menu}...` : 'Retry extension...', title: QUICK,
      run: go({ path: t.path, menu: t.menu, it, ids: [it.id], artifact: before, retry: true }) })),
    { id: 'image.undo_extension', label: 'Undo extension', title: 'To the trash', run: () => void undoExtension(it.id).catch(toastError) }] : [];
  // a file one of these was applied to: the same again from the file it started from, its settings as this try's
  const made = !many && it.applied_from != null ? mine.find(t => !t.keeps_source && t.menu === it.applied_with) : undefined;
  const retry: MenuEntry[] = made ? [{ id: 'image.retry', label: `Retry: ${made.menu}...`, title: `From the original, with other settings · ${QUICK}`,
    run: go({ path: made.path, menu: made.menu, it, ids: [it.id], artifact: it.applied_from!, retry: true }) }] : [];
  return { extend: longer.length ? [...extendEntries(longer, it, ids), ...again] : [], enhance: [...mine.filter(t => !t.keeps_source).map(entry), ...retry] };
}
