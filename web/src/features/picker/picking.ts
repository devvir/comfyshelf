// The gallery picker's one request at a time: a window asks (pick), the picker answers with what was chosen.
import { create } from 'zustand';
import type { Card } from '../../api/types';

export interface PickRequest {
  title: string;
  kind: 'videos' | 'images' | 'all';
  many: boolean;
  most?: number;  // with many: no more than this
  done: (cards: Card[]) => void;
}

export const usePicking = create<{ request: PickRequest | null }>(() => ({ request: null }));

/** Files of the gallery, chosen in a window, in the order they were picked (none: it was closed). */
export function pick(ask: Omit<PickRequest, 'done'>): Promise<Card[]> {
  usePicking.getState().request?.done([]);  // one at a time: a new request answers the last one with nothing
  return new Promise(resolve => usePicking.setState({ request: { ...ask, done: cards => { usePicking.setState({ request: null }); resolve(cards); } } }));
}
