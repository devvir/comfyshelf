import { describe, expect, it } from 'vitest';
import { bounds, nearest } from '../opening';
import type { Workflow } from '../doc';

const wf = (nodes: unknown[], groups: unknown[] = []) => ({ nodes, links: [], groups }) as unknown as Workflow;
const node = (id: number, x: number, y: number, w = 100, h = 50) => ({ id, type: 'Note', pos: [x, y], size: [w, h] });

describe('a large workflow opening', () => {
  it('the view is set from where the file places its nodes and groups, before any is drawn', () => {
    expect(bounds(wf([node(1, 0, 0), node(2, 900, 400, 300, 200)]))).toEqual({ x: 0, y: 0, width: 1200, height: 600 });
    expect(bounds(wf([node(1, 100, 100)], [{ title: 'g', bounding: [-50, 40, 400, 300] }]))).toEqual({ x: -50, y: 40, width: 400, height: 300 });
    expect(bounds(wf([]))).toBeNull();
  });
  it('the nodes nearest the middle of what is seen are drawn first', () => {
    const w = wf([node(1, 0, 0), node(2, 1000, 0), node(3, 480, 10), node(4, 5000, 3000)]);
    expect(nearest(w, [520, 30])).toEqual([3, 1, 2, 4]);
    expect(nearest(w, [5040, 3020])[0]).toBe(4);
  });
});
