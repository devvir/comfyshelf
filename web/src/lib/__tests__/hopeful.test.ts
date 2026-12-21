// api/hopeful.ts: shown at once, kept over what the server sends meanwhile, put back when refused.
import { describe, expect, it, vi } from 'vitest';
import { hopeful, over, unsettled } from '../../api/hopeful';
import { queryClient } from '../../api/queries';
import { jobsGone, jobsMoved, queuePaused } from '../../features/queue/hopeful';
import type { QueueData } from '../../api/types';

const gate = <T,>() => { let open!: (v: T) => void, fail!: (e: unknown) => void; const p = new Promise<T>((a, b) => { open = a; fail = b; }); return { p, open, fail }; };
const without = (n: number) => over<number[] | undefined>('nums', d => d && (d.includes(n) ? d.filter(x => x !== n) : d));
const tick = () => new Promise(r => setTimeout(r, 0));

describe('hopeful', () => {
  it('shows the change at once and keeps it over an answer that arrives meanwhile', async () => {
    queryClient.setQueryData(['nums', 'a'], [1, 2, 3]);
    const g = gate<string>(), done = hopeful([without(2)], () => g.p);
    await tick();
    expect(queryClient.getQueryData(['nums', 'a'])).toEqual([1, 3]);
    expect(unsettled('nums')).toBe(true);
    // the server, asked meanwhile, still lists it: the page does not show it again
    await queryClient.fetchQuery({ queryKey: ['nums', 'a'], queryFn: async () => [1, 2, 3, 4], staleTime: 0 });
    expect(queryClient.getQueryData(['nums', 'a'])).toEqual([1, 3, 4]);
    g.open('ok');
    expect(await done).toBe('ok');
    expect(unsettled('nums')).toBe(false);
    await queryClient.fetchQuery({ queryKey: ['nums', 'a'], queryFn: async () => [1, 2], staleTime: 0 });  // settled: the server's word again
    expect(queryClient.getQueryData(['nums', 'a'])).toEqual([1, 2]);
  });

  it('puts everything back when the request is refused, and passes the error on', async () => {
    queryClient.setQueryData(['nums', 'b'], [5, 6]);
    queryClient.setQueryData(['nums', 'c'], [6, 7]);
    const g = gate<void>(), done = hopeful([without(6)], () => g.p);
    await tick();
    expect(queryClient.getQueryData(['nums', 'b'])).toEqual([5]);
    expect(queryClient.getQueryData(['nums', 'c'])).toEqual([7]);
    g.fail(new Error('The disk is full.'));
    await expect(done).rejects.toThrow('The disk is full.');
    expect(queryClient.getQueryData(['nums', 'b'])).toEqual([5, 6]);
    expect(queryClient.getQueryData(['nums', 'c'])).toEqual([6, 7]);
    expect(unsettled('nums')).toBe(false);
  });
});

describe('the queue, shown at once', () => {
  const job = (id: string, pos: number) => ({ id, pos });
  const q = (ids: string[], more: object = {}) => ({ running: [], pending: ids.map((id, i) => job(id, i + 1)), total: ids.length, shown: ids.length,
    offset: 0, limit: 50, dups: 0, paused: false, ...more }) as unknown as QueueData;
  const apply = (layers: ReturnType<typeof jobsGone>, d: QueueData) => layers.reduce((x, l) => l.change(x, ['queue']) as QueueData, d);
  const order = (d: QueueData) => d.pending.map(j => j.id).join('');

  it('cancelled jobs leave the page and the count; the running one is shown stopping until its engine lets go', () => {
    const d = apply(jobsGone(['b', 'r']), q(['a', 'b', 'c'], { running: [{ id: 'r' }, { id: 's' }] }));
    expect(order(d)).toBe('ac');
    expect([d.total, d.shown, d.running]).toEqual([2, 2, [{ id: 'r', stopping: true }, { id: 's' }]]);
    expect(apply(jobsGone(['b']), d)).toBe(d);  // applied again: the same
  });

  it('moved jobs go where the server puts them', () => {
    const move = (ids: string[], to: string, ref?: string) => order(apply(jobsMoved(ids, to, ref, true), q(['a', 'b', 'c', 'd', 'e'])));
    expect(move(['d'], 'top')).toBe('dabce');
    expect(move(['a', 'c'], 'bottom')).toBe('bdeac');
    expect(move(['c', 'd'], 'up')).toBe('acdbe');
    expect(move(['b', 'c'], 'down')).toBe('adbce');
    expect(move(['a'], 'up')).toBe('abcde');
    expect(move(['e'], 'before', 'b')).toBe('aebcd');
    expect(move(['a'], 'after', 'c')).toBe('bcade');
    const l = jobsMoved(['d'], 'top', undefined, true), once = apply(l, q(['a', 'b', 'c', 'd']));
    expect(order(apply(l, once))).toBe('dabc');  // applied again: the same
    expect(once.pending.map(j => j.pos)).toEqual([1, 2, 3, 4]);
    expect(jobsMoved(['d'], 'top', undefined, false)).toEqual([]);  // sorted or searched: the list does not show the queue's order
  });

  it('a page among others: jobs sent to another page leave it; what the page cannot tell waits for the server', () => {
    const page2 = (ids: string[]) => q(ids, { offset: 50, shown: 150 });
    const move = (ids: string[], to: string, ref?: string) => order(apply(jobsMoved(ids, to, ref, true), page2(['a', 'b', 'c'])));
    expect(move(['b'], 'top')).toBe('ac');  // to the first page
    expect(move(['b'], 'bottom')).toBe('ac');  // to the last
    expect(move(['a'], 'up')).toBe('abc');  // its neighbour is on the page before: as the server says
    expect(move(['b'], 'down')).toBe('acb');
    expect(move(['b', 'x'], 'down')).toBe('abc');  // a job from another page joins the block
  });

  it('pause shows paused', () => {
    expect(apply(queuePaused(true), q(['a'])).paused).toBe(true);
  });
});

describe('a long press is a right click (lib/press.ts)', () => {
  it('does not take the page\'s first click for the tap of a lifting finger', async () => {
    const { longPressIsRightClick } = await import('../press');
    const clock = vi.spyOn(performance, 'now').mockReturnValue(120);  // 120 ms after the page opened
    const stop = longPressIsRightClick();
    let got = 0;
    const seen = () => { got += 1; };
    document.body.addEventListener('click', seen);
    document.body.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));  // moments after the page opened (the clock near 0)
    expect(got).toBe(1);
    document.body.removeEventListener('click', seen);
    stop(); clock.mockRestore();
  });
});
