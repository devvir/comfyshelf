// The gallery picker's one request at a time: a window asks (pick), the picker answers with what was chosen.
import { create } from 'zustand';
import type { Card } from '../../api/types';

export interface PickRequest {
  title: string;
  kind: 'videos' | 'images' | 'all' | (string & {});  // a kind's id (an extension's too: lib/kinds.ts), or pictures and videos both
  many: boolean;
  first?: 'videos' | 'images';  // with kind 'all': which of the two the window opens on (videos, unless said)
  most?: number;  // with many: no more than this
  /** An extension that keeps pictures of its own (app/owned.py): the window lists them beside the gallery's, a file from
   *  the device becomes one of them (not the gallery's), and a picture chosen from the gallery is taken as one too. What
   *  is answered is then always one of the extension's own. label: what its pictures are called ("Movies"). */
  own?: { id: string; label: string };
  done: (cards: Card[]) => void;
}

export const usePicking = create<{ request: PickRequest | null }>(() => ({ request: null }));

/** Files of the gallery, chosen in a window, in the order they were picked (none: it was closed). */
export function pick(ask: Omit<PickRequest, 'done'>): Promise<Card[]> {
  usePicking.getState().request?.done([]);  // one at a time: a new request answers the last one with nothing
  return new Promise(resolve => usePicking.setState({ request: { ...ask, done: cards => { usePicking.setState({ request: null }); resolve(cards); } } }));
}
