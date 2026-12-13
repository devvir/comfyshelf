// What an action does to the cards shown, as layers for hopeful(): the gallery's pages and the single images the
// side panel reads. Each gives the same result applied twice.
import type { QueryKey } from '@tanstack/react-query';
import { over, type Layer } from './hopeful';
import { K } from './keys';
import type { Card, ImagesPage } from './types';

/** These images, changed: on every page that lists them, and where one is read alone. */
export function cardsChanged(ids: number[], change: Partial<Card> | ((c: Card) => Card)): Layer[] {
  const these = new Set(ids), to = typeof change === 'function' ? change : (c: Card) => ({ ...c, ...change });
  return [
    over<ImagesPage | undefined>(K.images, d => d && (d.items.some(x => these.has(x.id)) ? { ...d, items: d.items.map(x => these.has(x.id) ? to(x) : x) } : d)),
    over<Card | undefined>(K.image, (d, key: QueryKey) => d && these.has(key[1] as number) ? to(d) : d),
  ];
}

/** These images, gone from the lists (deleted, or moved out of the view). */
export function cardsGone(ids: number[]): Layer[] {
  const these = new Set(ids);
  return [over<ImagesPage | undefined>(K.images, d => {
    if (!d) return d;
    const items = d.items.filter(x => !these.has(x.id));
    return items.length === d.items.length ? d : { ...d, items, total: Math.max(0, d.total - (d.items.length - items.length)) };
  })];
}
