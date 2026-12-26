import { describe, expect, it } from 'vitest';
import { TABS, tabOf } from '../tabs';

describe('tabs', () => {
  it('are found from features/*/tab.tsx, in order, each once', () => {
    expect(TABS.length).toBeGreaterThan(3);  // whichever there are: a new tab is its own file, not a line here
    expect(TABS.map(t => t.order)).toEqual([...TABS.map(t => t.order)].sort((a, b) => a - b));
    expect(new Set(TABS.map(t => t.id)).size).toBe(TABS.length);
  });
  it('an unknown one is the first', () => expect(tabOf('gone').id).toBe('start'));
  it('the bar: Start, Gallery, Queue, Canvas, Explore; the rest from the menu or an icon', async () => {
    const { BAR_TABS } = await import('../tabs');
    expect(BAR_TABS.map(t => t.id)).toEqual(['start', 'gallery', 'queue', 'canvas', 'explore']);
  });
});

describe('tools', async () => {
  const { toolGroups, toolOf, tools } = await import('../tools');
  it('are found from features/*/tool.tsx, each on its page, grouped, each once', () => {
    expect(toolGroups('library').map(g => [g.group, g.tools.map(t => t.id)])).toEqual([
      ['Your library', ['models', 'workflows', 'prompts', 'cleanup']], ['Engine', ['packs', 'downloads', 'import']]]);
    expect(toolGroups('tools').map(g => [g.group, g.tools.map(t => t.id)])).toEqual([
      ['Image tools', ['enhance', 'auto', 'convert', 'inspect']], ['Engine', ['comfyui', 'instructions']]]);
    expect(new Set(tools.all().map(t => t.id)).size).toBe(tools.all().length);
    expect(toolOf(undefined).id).toBe('models');
  });
});
