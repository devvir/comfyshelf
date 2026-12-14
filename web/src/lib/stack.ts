// Stacks: the images that are variations of one picture (the same prompt, seed, model... differing only in the
// Z fields: CFG, steps, LoRA strength...) folded into one card. Z is picked in the toolbar; a stack's layers are
// its Z values in order, and the gallery can show one layer of every stack at once.
import type { Card } from '../api/types';
import { bucket, distinct, exact, fieldValue, valueOf } from './compare';

/** What makes an image the image it is; the fields not in Z (nor in the compare axes) tell stacks apart. */
export const IDENTITY = ['prompt', 'model', 'lora', 'lora_strength', 'seed', 'sampler', 'scheduler', 'steps', 'cfg', 'dims'];

export interface Stack { key: string; cards: Card[]; layers: string[] }  // cards in Z order, one per layer

/** The items as stacks (one card each when z is empty), in the order their first card comes. */
export function stacks(items: Card[], z: string[], except: string[] = []): Stack[] {
  if (!z.length) return items.map(it => ({ key: String(it.id), cards: [it], layers: [''] }));
  const idf = exact(IDENTITY.filter(f => !z.includes(f) && !except.includes(f)));  // each prompt its own, also where similar ones share a row
  z = exact(z);
  const by = bucket(items, it => idf.map(f => fieldValue(it, f)).join('\u0000'));
  return [...by].map(([key, cards]) => {
    const order = distinct(cards, z), at = new Map(order.map((v, i) => [v, i]));
    const sorted = [...cards].sort((a, b) => at.get(valueOf(a, z))! - at.get(valueOf(b, z))!);
    return { key, cards: sorted, layers: sorted.map(c => valueOf(c, z)) };
  });
}

/** Every Z value present, in order (the gallery's layers). */
let last: { items: Card[]; z: string[]; out: string[] } | null = null;
/** The last answer is kept: every cell of a Matrix asks for the same page's layers. */
export function layersOf(items: Card[], z: string[]): string[] {
  if (!last || last.items !== items || last.z !== z) last = { items, z, out: distinct(items, exact(z)) };
  return last.out;
}

/** What a stack shows for one layer: its card there, or the nearest below (blurred) or above (faded). */
export function atLayer(st: Stack, layers: string[], layer: string): { card: Card; where: 'here' | 'below' | 'above' } | null {
  const k = layers.indexOf(layer);
  if (k < 0) return null;
  const has = new Map(st.layers.map((v, i) => [v, st.cards[i]]));
  if (has.has(layer)) return { card: has.get(layer)!, where: 'here' };
  for (let i = k - 1; i >= 0; i--) if (has.has(layers[i])) return { card: has.get(layers[i])!, where: 'below' };
  for (let i = k + 1; i < layers.length; i++) if (has.has(layers[i])) return { card: has.get(layers[i])!, where: 'above' };
  return null;
}

/** A stack pinned over the gallery, by what puts an image in it rather than by its cards: an image generated (or
 *  being generated) after it was pinned joins it. key: its stack's (stacks(), with except); within: the fields that
 *  placed it (a group's field, the Matrix's axes), at: their values there. */
export interface Pin { key: string; except: string[]; within: (string | string[])[]; at: string[];
  passing?: boolean }  // opened by the arrows on their way through: they walk on out of it at its ends (pinned by hand: they stay in)

export const pinOf = (st: Stack, except: string[] = [], within: (string | string[])[] = [], passing = false): Pin =>
  ({ key: st.key, except, within, at: within.map(f => valueOf(st.cards[0], f)), passing });

/** The pinned stack's cards among these items, in Z order; none when it has none here. */
export function inPin(items: Card[], z: string[], pin: Pin): Card[] {
  const here = pin.within.length ? items.filter(it => pin.within.every((f, i) => valueOf(it, f) === pin.at[i])) : items;
  return stacks(here, z, pin.except).find(st => st.key === pin.key)?.cards ?? [];
}
