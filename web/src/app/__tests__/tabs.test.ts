import { describe, expect, it } from 'vitest';
import { TABS, tabOf } from '../tabs';

describe('tabs', () => {
  it('are found from features/*/tab.tsx, in order, each once', () => {
    expect(TABS.length).toBeGreaterThan(3);  // whichever there are: a new tab is its own file, not a line here
    expect(TABS.map(t => t.order)).toEqual([...TABS.map(t => t.order)].sort((a, b) => a - b));
    expect(new Set(TABS.map(t => t.id)).size).toBe(TABS.length);
  });
  it('an unknown one is the first', () => expect(tabOf('gone').id).toBe('start'));
});

describe('tools', async () => {
  const { TOOLS, toolGroups, toolOf } = await import('../tools');
  it('are found from features/*/tool.tsx, grouped, each once', () => {
    expect(toolGroups().map(g => [g.group, g.tools.map(t => t.id)])).toEqual([
      ['Your library', ['models', 'workflows', 'prompts', 'cleanup']], ['Image tools', ['enhance', 'auto', 'convert', 'inspect']], ['Engine', ['packs', 'downloads', 'comfyui', 'import']]]);
    expect(new Set(TOOLS.map(t => t.id)).size).toBe(TOOLS.length);
    expect(toolOf(undefined).id).toBe('models');
  });
});
