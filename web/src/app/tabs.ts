// The tabs: each feature that is a tab has a tab.tsx exporting `tab` (a TabDef), found here by its file name.
// A new tab is one new file (features/<name>/tab.tsx); nothing else changes.
import type { ComponentType } from 'react';
import type { IconName } from '../ui';

export interface TabDef {
  id: string;
  label: string;
  /** On a phone's tab bar. */
  icon: IconName;
  /** Left to right, smallest first. */
  order: number;
  View: ComponentType;
  /** Shown beside the label: a count, a warning. */
  Badge?: ComponentType;
  /** The field of the ui store that says where in the tab you are (the Tools tab's tool, Help's page, the gallery's
   * open tab): it goes into the address and the browser's history with the tab, so Back returns to it. */
  place?: 'tool' | 'doc' | 'gtab' | 'edit';
}

const found = import.meta.glob<{ tab: TabDef }>('../features/*/tab.tsx', { eager: true });

export const TABS: TabDef[] = Object.values(found).map(m => m.tab).sort((a, b) => a.order - b.order);

/** The tab with this id (the first, for one that no longer exists). */
export const tabOf = (id: string): TabDef => TABS.find(t => t.id === id) ?? TABS[0];
