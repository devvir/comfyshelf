// A picture's Convert to video submenu: one entry per template in the user's list (Tools > Convert to video, the
// setting convert.menu.entries), each opening New task with that template for the picture, or for every picture
// selected. Hovering an entry gives its description. Built at once from the settings the page has loaded.
import { K, queryClient } from '../../api/queries';
import type { Card, Pref } from '../../api/types';
import { isVideo } from '../../lib/format';
import type { MenuEntry } from '../../ui';
import { newTask } from '../gallery/actions';

export const TEMPLATE = 'template:';  // New task's workflow for a template (app/converting.py)
export type VideoTemplate = { path: string; name: string; description: string };

export const videoTemplates = (): VideoTemplate[] =>
  (queryClient.getQueryData<Pref[]>([K.prefs])?.find(p => p.key === 'convert.menu.entries')?.value as VideoTemplate[] | undefined) ?? [];

/** The submenu for a picture (it) and the cards picked with it; none for a video, an image being made, or no entries. */
export function convertMenu(it: Card, picked: Card[]): MenuEntry | null {
  const list = videoTemplates();
  if (!list.length || it.making || isVideo(it.path)) return null;
  const pictures = picked.includes(it) ? picked.filter(c => !c.making && !isVideo(c.path)) : [it];
  const n = pictures.length;
  return { label: n > 1 ? `Convert ${n} to video` : 'Convert to video', sub: list.map(e => ({
    label: `${e.name}...`, title: e.description || e.name, run: () => newTask(it, pictures, TEMPLATE + e.path) })) };
}
