// The windows that open over the page: each feature that has one has a window.tsx exporting `window` (a WindowDef),
// found here by its file name. A new window is one new file (features/<name>/window.tsx); nothing else changes.
import type { ComponentType } from 'react';

export interface WindowDef {
  /** What a failure inside it is reported as. */
  name: string;
  /** The window itself: mounted with the page, it shows when its feature asks for it. */
  View: ComponentType;
  /** Their order in the page, smallest first (a later one opens over an earlier one). */
  order: number;
  /** Closes it: what the report of a failure inside it offers, beside Try again. */
  close?: () => void;
}

const found = import.meta.glob<{ window: WindowDef }>('../features/*/window.tsx', { eager: true });

export const WINDOWS: WindowDef[] = Object.values(found).map(m => m.window).sort((a, b) => a.order - b.order);
