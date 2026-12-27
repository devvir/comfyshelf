// A picture's Convert to video submenu: the model families that make a video from a picture, and Custom, the user's own
// saved workflows that do. Each opens New task on that family or workflow, for the picture or for every picture
// selected. With several, first of all: one video from all of them (togetherEntries). Which families are shown, and in what order: Tools > Convert to video (the setting convert.menu.families).
import { client, ok } from '../../api/client';
import { K, queryClient } from '../../api/queries';
import type { Card, Pref, VideoMenuEntry } from '../../api/types';
import { isPicture } from '../../lib/format';
import { reading, type MenuEntry } from '../../ui';
import { applicable, applicableRead, togetherEntries } from '../apply/applying';
import { newTask } from '../gallery/actions';
import { entriesFor } from '../../app/imageMenu';

export const CUSTOM = 'custom';  // the user's own workflows, as the setting names them
// kept while the page is open: a menu is built at once, with nothing else watching these
const KEPT = { gcTime: Infinity, staleTime: 600_000 };
export const familiesQuery = { queryKey: [K.convertFamilies], queryFn: () => ok(client.GET('/api/convert/families')), ...KEPT };
export const customQuery = { queryKey: [K.convertCustom], queryFn: () => ok(client.GET('/api/convert/custom')), ...KEPT, staleTime: 0 };  // (an engine away tells of none: asked again with each menu)

/** Asked for as the page loads, and again once out of date: the next menu has them. */
export function readMenu() {
  void queryClient.prefetchQuery(familiesQuery);
  void queryClient.prefetchQuery(customQuery);
}

/** The user's saved workflows that make a video from a picture, as last read. */
export const customNow = () => queryClient.getQueryData<VideoMenuEntry[]>(customQuery.queryKey) ?? [];

/** The setting as a list of all there is: each key in the user's order, shown or not; the ones it does not name (a new
 * family) after them, shown. */
export function arranged(setting: string[], keys: string[]): { key: string; shown: boolean }[] {
  const said = setting.map(x => ({ key: x.replace(/^-/, ''), shown: !x.startsWith('-') })).filter(x => keys.includes(x.key));
  return [...said, ...keys.filter(k => !said.some(x => x.key === k)).map(key => ({ key, shown: true }))];
}

/** The submenu for a picture (it) and the cards picked with it; none for a video, an image being made, or an empty menu. */
export function convertMenu(it: Card, picked: Card[]): MenuEntry | null {
  if (it.making || !isPicture(it.path)) return null;
  const pictures = picked.includes(it) ? picked.filter(c => !c.making && isPicture(c.path)) : [it], n = pictures.length, label = n > 1 ? `Convert ${n} to video` : 'Convert to video';
  // not read yet (the page just opened): the entry is there, and its families come while the menu is open
  if (!queryClient.getQueryData(familiesQuery.queryKey) || !applicableRead()) return reading('image.convert', label, Promise.all([queryClient.ensureQueryData(familiesQuery), applicable()]).then(() => submenu(it, pictures)));
  readMenu();
  const sub = submenu(it, pictures);
  return sub.length ? { id: 'image.convert', label, sub } : null;
}

function submenu(it: Card, pictures: Card[]): MenuEntry[] {
  const families = queryClient.getQueryData<VideoMenuEntry[]>(familiesQuery.queryKey) ?? [], own = queryClient.getQueryData<VideoMenuEntry[]>(customQuery.queryKey) ?? [];
  const setting = queryClient.getQueryData<Pref[]>([K.prefs])?.find(p => p.key === 'convert.menu.families')?.value as string[] | undefined;
  const entry = (e: VideoMenuEntry): MenuEntry => ({ id: `image.convert.${e.key}`, label: `${e.label}...`, run: () => newTask(it, pictures, e.workflow) });
  const each = arranged(setting ?? [], [...families.map(f => f.key), CUSTOM]).filter(x => x.shown).flatMap((x): MenuEntry[] => {
    if (x.key === CUSTOM) return own.length ? [{ label: 'Custom', sub: own.map(entry) }] : [];
    return families.filter(f => f.key === x.key).map(entry);
  });
  const more = entriesFor(it, pictures, false, 'video');
  if (pictures.length < 2) return more.length ? [...each, ...(each.length ? ['-' as const] : []), ...more] : each;
  const all = [...togetherEntries(pictures), ...more];
  return all.length ? [{ h: 'One video from all' }, ...all, ...(each.length ? ['-' as const, { h: 'A video of each' }, ...each] : [])] : each;
}
