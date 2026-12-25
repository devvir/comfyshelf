import { describe, expect, it } from 'vitest';
import { together } from '../together';

/** A request that waits to be let go, and what was asked. */
function server() {
  const asked: number[][] = [], waiting: { ok: (n: number) => void; bad: (e: Error) => void }[] = [];
  return { asked, waiting, send: (items: number[]) => { asked.push(items); return new Promise<number>((ok, bad) => waiting.push({ ok, bad })); } };
}
const turn = () => new Promise(r => setTimeout(r));

describe('together', () => {
  it('sends the first at once, and those made meanwhile as one, said once', async () => {
    const s = server(), said: number[] = [];
    const go = together(s.send, items => said.push(items.length));
    const all = [go([1]), go([2]), go([3, 4]), go([5])];
    expect(s.asked).toEqual([[1]]);
    s.waiting[0].ok(1);
    await turn();
    expect(s.asked).toEqual([[1], [2, 3, 4, 5]]);
    const late = go([6]);  // made while the second is on its way: the third
    s.waiting[1].ok(4);
    await turn();
    s.waiting[2].ok(1);
    expect(await Promise.all([...all, late])).toEqual([1, 4, 4, 4, 1]);
    expect(said).toEqual([1, 4, 1]);
  });

  it('a request that fails is told to those in it only', async () => {
    const s = server(), said: number[] = [];
    const go = together(s.send, items => said.push(items.length));
    const first = go([1]), second = go([2]);
    s.waiting[0].bad(new Error('no'));
    await expect(first).rejects.toThrow('no');
    await turn();
    s.waiting[1].ok(1);
    expect(await second).toBe(1);
    expect(said).toEqual([1]);
  });
});
