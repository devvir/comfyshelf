// The Merge window: the videos chosen in the gallery, in the order they were picked.
import { create } from 'zustand';
import type { Card } from '../../api/types';

export const useMerge = create<{ cards: Card[] | null }>(() => ({ cards: null }));
export const openMerge = (cards: Card[]) => useMerge.setState({ cards });
