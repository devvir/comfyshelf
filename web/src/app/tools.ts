// The tools of the Tools and Library pages: each feature with tools has a tool.tsx exporting `tools` (ToolDefs),
// found here by file name, or from an extension's `tools`. A new tool is one new file (or one more entry in its
// feature's tool.tsx); nothing else changes. Library holds what you have (models, workflows, prompts, node packs); Tools what works on it (Enhance,
// Inspect, ComfyUI). Settings are taste, and don't depend on what you have.
import type { ComponentType } from 'react';
import { byOrder, point } from '../lib/points';
import { useUi } from '../store/ui';

export type ToolPage = 'tools' | 'library';

export interface ToolDef {
  id: string;
  label: string;
  /** The page it is on: Tools or Library (each a tab, opened from the menu). */
  page: ToolPage;
  /** Its heading in the page's sidebar ("Your library", "Engine"). */
  group: string;
  /** Top to bottom, smallest first (groups by their first tool). */
  order: number;
  View: ComponentType;
  /** Something to look at: shown beside it, and on the Tools tab. Renders nothing when all is well. */
  Alert?: ComponentType;
  /** What the Tools search looks through in it ("models"): its view narrows its list to useToolSearch(). None: no
   * search in this tool. */
  search?: string;
}

/** The Tools search as typed, and whether some words match it (every word typed, in any of them, any case). */
export const useToolSearch = () => useUi(u => u.toolq.trim());
export { matches } from '../lib/match';  // every word typed, path parts as "out/dre" (lib/match.ts)

const found = import.meta.glob<{ tools: ToolDef[] }>('../features/*/tool.tsx', { eager: true });

export const tools = point<ToolDef>('tools', Object.values(found).flatMap(m => m.tools), byOrder);

/** The tool with this id (the first, for one that no longer exists). */
export const toolOf = (id: string | null | undefined): ToolDef => tools.all().find(t => t.id === id) ?? tools.all()[0];

/** A page's tools by group, in order. */
export function toolGroups(page: ToolPage): { group: string; tools: ToolDef[] }[] {
  const out: { group: string; tools: ToolDef[] }[] = [];
  for (const t of tools.all().filter(x => x.page === page)) (out.find(g => g.group === t.group) ?? out[out.push({ group: t.group, tools: [] }) - 1]).tools.push(t);
  return out;
}
