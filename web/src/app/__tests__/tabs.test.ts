import { describe, expect, it } from 'vitest';
import { TABS, tabOf } from '../tabs';

describe('tabs', () => {
  it('are found from features/*/tab.tsx, in order, each once', () => {
    expect(TABS.map(t => t.id)).toEqual(['start', 'gallery', 'canvas', 'queue', 'models', 'workflows', 'prompts', 'manager']);
    expect(new Set(TABS.map(t => t.id)).size).toBe(TABS.length);
  });
  it('an unknown one is the first', () => expect(tabOf('gone').id).toBe('start'));
});
