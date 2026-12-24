import { describe, expect, it, vi } from 'vitest';

const shown: string[] = [], hidden: string[] = [];
vi.mock('@mantine/notifications', () => ({ notifications: {
  show: (o: { id: string }) => { shown.push(o.id); return o.id; }, hide: (id: string) => { hidden.push(id); }, update: () => {},
} }));

describe('toast', () => {
  it('shows the newest at once: past the limit, the oldest gives way', async () => {
    const { toast, SHOWN } = await import('../notify');
    for (let i = 0; i <= SHOWN; i++) toast(`message ${i}`);
    expect(shown).toHaveLength(SHOWN + 1);
    expect(hidden).toEqual([shown[0]]);
  });
});
