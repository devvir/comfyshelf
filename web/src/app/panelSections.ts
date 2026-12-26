// The side panel's groups for an image, top to bottom (attributes, model, sampling, prompt, similar, file): each feature that has something to show about an image
// has a panel.tsx exporting `sections` (PanelSection[]), found here by its file name, or from an extension's
// `sections`. A new group is one new file.
import type { ComponentType, ReactNode } from 'react';
import type { ImageDetail } from '../api/types';
import { byOrder, point } from '../lib/points';

export interface PanelSection {
  id: string;            // kept open or closed under this name
  title: string;
  /** Top to bottom, smallest first. */
  order: number;
  /** Whether this image has the group at all (default: always). */
  when?: (d: ImageDetail) => boolean;
  /** Shown beside the title, also while the group is closed. */
  aside?: (d: ImageDetail) => ReactNode;
  View: ComponentType<{ d: ImageDetail }>;
}

const found = import.meta.glob<{ sections: PanelSection[] }>('../features/*/panel.tsx', { eager: true });

export const sections = point<PanelSection>('sections', Object.values(found).flatMap(m => m.sections), byOrder);
