// The image attributes (app/attributes): what an image can have, of which type, and where each shows. Read once;
// they change only when an extension is installed or Settings changes them.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { matchModes, type UiState } from '../../store/ui';
import { extensionsRun } from '../../extension/run';
import { hasLook } from './ui';

export type Attribute = components['schemas']['Attribute'];
export type AttributeType = components['schemas']['AttributeType'];

const KEY = ['attributes'];
const OURS = /^(core_|custom$)/;
/** The attributes. Those of an extension, or of a type of one, wait for its page code, which has their look; no others do. */
const load = async () => {
  const run = extensionsRun().catch(() => {}), got = await ok(client.GET('/api/attributes'));
  if (got.attributes.some(a => !OURS.test(a.module) || !hasLook(a.type))) await run;
  matchModes.clear();
  for (const a of got.attributes) for (const p of a.params) if (p.mode) matchModes.set(p.name, a.key);
  return got;
};
export const loadAll = load;
export const useAttributes = () => useQuery({ queryKey: KEY, queryFn: load, staleTime: Infinity }).data?.attributes;
/** Whether they are known (or could not be read): the cards wait for it, as their captions and menus are made of them. */
export const useAttributesRead = () => useQuery({ queryKey: KEY, queryFn: load, staleTime: Infinity }).isFetched;
/** Once they are read. */
export const attributesRead = () => queryClient.ensureQueryData({ queryKey: KEY, queryFn: load, staleTime: Infinity }).then(d => d.attributes);
/** As far as they are known (loaded once the page has asked). */
export const known = () => queryClient.getQueryData<Awaited<ReturnType<typeof load>>>(KEY)?.attributes ?? [];

/** The sidebar's filters, in order. */
export const inSidebar = (all: Attribute[]) => all.filter(a => a.filter && a.show.sidebar != null).sort((a, b) => a.show.sidebar! - b.show.sidebar!);

/** An attribute's name by its key in the address ("coll": Collection). */
export const labelOf = (key: string) => known().find(a => a.key === key)?.label ?? key;

/** How many filters narrow the gallery: picked values, the search, and values that narrow by themselves (days, seed ranges). */
export function narrowing(u: Pick<UiState, 'f' | 'q' | 'p'>, all: Attribute[] = known()): number {
  const own = all.flatMap(a => a.params).filter(p => p.narrows && u.p[p.name]);
  return Object.keys(u.f).length + (u.q ? 1 : 0) + own.length;
}

/** Whether this user shows an attribute in a place (it may be switched off altogether: not known then). */
export const shownIn = (id: string, place: 'card' | 'panel' | 'create' | 'axis') => !!known().find(a => a.id === id)?.show[place];
/** The attributes people give that this user shows on cards (stars have a place of their own there). */
export const onCards = () => known().filter(a => a.settable && a.show.card && a.id !== 'stars');
/** What this user shows on cards, as one text ("model,seed,..."): a card draws again only when that changes. */
export const useOnCards = () => useQuery({ queryKey: KEY, queryFn: load, staleTime: Infinity, select: d => d.attributes.filter(a => a.show.card).map(a => a.id).join() }).data ?? '';
