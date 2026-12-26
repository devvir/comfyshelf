// Ways to compare two images: each a file in modes/ exporting `mode`, found here, or from an extension's
// `compareModes`. A new way is one new file.
import type { ComponentType } from 'react';
import type { Card } from '../../api/types';
import { byOrder, point } from '../../lib/points';
import type { SharedView } from './view';

export interface ModeProps<O = Record<string, number>> {
  a: Card; b: Card;
  /** Each image's URL. */
  src: (c: Card) => string;
  view: SharedView;
  /** The mode's own options (the slider's position, the difference's gain), kept while the window is open. */
  opts: O; setOpts: (o: O) => void;
}

export interface CompareMode {
  id: string;
  label: string;
  order: number;
  /** Its options' starting values. */
  opts?: Record<string, number>;
  View: ComponentType<ModeProps>;
  /** Its controls, in the window's bar. */
  Controls?: ComponentType<ModeProps>;
}

const found = import.meta.glob<{ mode: CompareMode }>('./modes/*.tsx', { eager: true });
export const compareModes = point<CompareMode>('compareModes', Object.values(found).map(m => m.mode), byOrder);
