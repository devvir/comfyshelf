// Flaws in the side panel: each flaw with the checkers that raised it, "hands (Counts), face (Counts, Vision)".
// A flaw no checker raised (set by hand) is named alone.
import type { ImageDetail, Inspection } from '../../../api/types';
import type { ModuleUI } from '../ui';

/** Each flaw with the checkers that flagged the image for it. */
export function flawsBy(flaws: string[], names: Record<string, string>, found: Inspection[]): string {
  return flaws.map(f => {
    const by = found.filter(r => r.verdict === 'flagged' && r.flaws.includes(f)).map(r => r.label);
    return `${names[f] ?? f}${by.length ? ` (${by.join(', ')})` : ''}`;
  }).join(', ') || 'none';
}

export const ui: ModuleUI = {
  module: 'core_inspection',
  texts: {
    flaws: (v, a, of) => flawsBy((Array.isArray(v) ? v : v == null || v === '' ? [] : [v]).map(String),
      (a.options.choices ?? {}) as Record<string, string>, (of as ImageDetail).inspections ?? []),
  },
};
