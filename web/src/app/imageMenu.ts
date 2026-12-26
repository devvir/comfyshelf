// What can be done with a picture or a video, from its menu: each feature with something to offer has an imageMenu.ts
// exporting `imageMenu` (ImageActions), found here by file name, or from an extension's `imageMenu`. A new entry is one
// new file. Each is a command too (image.<id>), so it can be given keys.
import type { Card } from '../api/types';
import { create } from 'zustand';
import { byOrder, point } from '../lib/points';
import type { IconName, MenuEntry } from '../ui';

export interface ImageAction {
  /** Its command is image.<id>. */
  id: string;
  /** What the command is called in the Shortcuts window. */
  label: string;
  /** Its keys as it comes. */
  keys?: string[];
  /** Among the menu's entries of this kind, top to bottom, smallest first. */
  order: number;
  /** Its entry (or entries) for this file; picked: the files selected with it, or it alone. None: not offered. */
  entry: (it: Card, picked: Card[]) => MenuEntry | MenuEntry[] | null;
  /** In a submenu of the menu instead: video, Convert to video. */
  inside?: 'video';
  /** What a click on its card opens instead of the side panel: it stands for something that is worked on elsewhere (a scene of a
   *  movie not finished yet). The card shows the icon. A double click, and Show details in its menu, open the side panel. */
  stands?: (it: Card) => { label: string; icon: IconName; run: () => void } | null;
  /** A button of the bar under the selection, for these files. */
  button?: (picked: Card[]) => { label: string; run: () => void } | null;
  /** It changes nothing: offered in another user's space too. */
  looks?: boolean;
}

const found = import.meta.glob<{ imageMenu: ImageAction[] }>('../features/*/imageMenu.ts', { eager: true });

export const imageActions = point<ImageAction>('imageMenu', Object.values(found).flatMap(m => m.imageMenu), byOrder);

/** The entries for a file, each named as its command. */
export const entriesFor = (it: Card, picked: Card[], look: boolean, inside?: 'video'): MenuEntry[] => imageActions.all().filter(a => (a.looks || !look) && a.inside === inside).flatMap(a => {
  const got = a.entry(it, picked), list = Array.isArray(got) ? got : got ? [got] : [];
  return list.map((e, i) => typeof e === 'object' && !('h' in e) && !e.id && !i ? { ...e, id: `image.${a.id}` } : e);
});
const useStandsAt = create<{ n: number }>(() => ({ n: 0 }));
/** What cards stand for has changed (an extension's to say, when what it goes by is read again). */
export const standsChanged = () => useStandsAt.setState(x => ({ n: x.n + 1 }));
/** What a file's card stands for (none: itself). */
export const standsFor = (it: Card) => it.making ? null : imageActions.all().reduce<ReturnType<NonNullable<ImageAction['stands']>>>((got, a) => got ?? a.stands?.(it) ?? null, null);
/** The buttons for these files in the bar under the selection. */
export const buttonsFor = (picked: Card[], look: boolean) => imageActions.all().filter(a => a.looks || !look).flatMap(a => a.button?.(picked) ?? []);

/** The same in the card, drawn again only when it is something else: its icon and its label. */
export function useStandsFor(it: Card) {
  imageActions.use();
  const said = useStandsAt(() => { const x = standsFor(it); return x ? `${x.icon} ${x.label}` : ''; }), at = said.indexOf(' ');
  return said ? { icon: said.slice(0, at) as IconName, label: said.slice(at + 1) } : null;
}
