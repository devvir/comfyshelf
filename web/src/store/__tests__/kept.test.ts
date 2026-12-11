// What the browser keeps belongs to one user: another user signing in on the same browser starts from nothing, and
// each finds their own again.
import { describe, expect, it } from 'vitest';
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { keepFor, perUser } from '../kept';

const make = () => create<{ q: string; set: (q: string) => void }>()(persist(set => ({ q: '', set: q => set({ q }) }), { name: 'test-kept' }));

describe('per-user stores', () => {
  it('lets go of one user\'s state for the next, and finds each one\'s again', async () => {
    const s = perUser(make(), 'test-kept');
    keepFor({ user: 1, root: true });
    s.getState().set('root search');
    keepFor({ user: 2, root: false });
    expect(s.getState().q).toBe('');
    s.getState().set('bea search');
    keepFor({ user: 3, root: false });
    expect(s.getState().q).toBe('');
    keepFor({ user: 2, root: false });
    await Promise.resolve();
    expect(s.getState().q).toBe('bea search');
    keepFor({ user: 1, root: true });
    await Promise.resolve();
    expect(s.getState().q).toBe('root search');
    expect(localStorage.getItem('test-kept@2')).toContain('bea search');
  });

  it('a store made after the page changed hands starts as that user', () => {
    keepFor({ user: 2, root: false });
    const late = perUser(make(), 'test-kept');
    expect(late.persist.getOptions().name).toBe('test-kept@2');
  });
});
