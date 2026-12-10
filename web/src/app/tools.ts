// The Tools tab's tools: each feature with tools has a tool.tsx exporting `tools` (ToolDefs), found here by file
// name. A new tool is one new file (or one more entry in its feature's tool.tsx); nothing else changes.
// Tools work on your things (models, workflows, prompts, the engine); settings (the gear) are taste, and don't
// depend on what you have.
import type { ComponentType } from 'react';
import { useUi } from '../store/ui';

export interface ToolDef {
  id: string;
  label: string;
  /** Its heading in the sidebar ("Your library", "Engine"). */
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
export function matches(q: string, ...texts: (string | null | undefined)[]): boolean {
  if (!q) return true;
  const all = texts.filter(Boolean).join(' ').toLowerCase();
  return q.toLowerCase().split(/\s+/).every(w => all.includes(w));
}

const found = import.meta.glob<{ tools: ToolDef[] }>('../features/*/tool.tsx', { eager: true });

export const TOOLS: ToolDef[] = Object.values(found).flatMap(m => m.tools).sort((a, b) => a.order - b.order);

/** The tool with this id (the first, for one that no longer exists). */
export const toolOf = (id: string | null | undefined): ToolDef => TOOLS.find(t => t.id === id) ?? TOOLS[0];

/** The tools by group, in order. */
export function toolGroups(): { group: string; tools: ToolDef[] }[] {
  const out: { group: string; tools: ToolDef[] }[] = [];
  for (const t of TOOLS) (out.find(g => g.group === t.group) ?? out[out.push({ group: t.group, tools: [] }) - 1]).tools.push(t);
  return out;
}
