import { describe, expect, it } from 'vitest';
import { add, afterRun, connect, copyOf, disconnect, empty, fits, linkOf, paste, remove, setWidget, type CanvasWidget, type NodeDef, type Workflow } from '../doc';
import { pngText } from '../png';

const DEFS: Record<string, NodeDef> = {
  Loader: { name: 'Loader', input: { required: { ckpt: [['a.safetensors', 'b.safetensors']] } }, output: ['MODEL', 'VAE'] },
  Sampler: {
    name: 'Sampler', input_order: { required: ['model', 'seed', 'steps', 'sampler'] },
    input: { required: { model: ['MODEL'], seed: ['INT', { default: 0, min: 0, max: 100 }], steps: ['INT', { default: 20, min: 1, max: 50 }], sampler: [['euler', 'dpmpp']] } },
    output: ['LATENT'],
  },
};
const LAYOUT: Record<string, CanvasWidget[]> = {
  Loader: [{ name: 'ckpt', input: 'ckpt', prompt: true }],
  Sampler: [{ name: 'seed', input: 'seed', prompt: true }, { name: 'control_after_generate', input: null, prompt: false, control_of: 'seed', default: 'randomize' },
    { name: 'steps', input: 'steps', prompt: true }, { name: 'sampler', input: 'sampler', prompt: true }],
};

function two(): [Workflow, number, number] {
  let wf = empty(), a: number, b: number;
  [wf, a] = add(wf, 'Loader', DEFS.Loader, LAYOUT.Loader, [0, 0]);
  [wf, b] = add(wf, 'Sampler', DEFS.Sampler, LAYOUT.Sampler, [400, 0]);
  return [wf, a, b];
}

describe('the workflow document', () => {
  it('adds nodes with sockets for non-widget inputs and widgets at their defaults', () => {
    const [wf, , b] = two(), n = wf.nodes.find(x => x.id === b)!;
    expect(n.inputs!.map(i => i.name)).toEqual(['model']);
    expect(n.widgets_values).toEqual([0, 'randomize', 20, 'euler']);
    expect(n.outputs![0]).toMatchObject({ type: 'LATENT', links: [] });
  });

  it('connects, replaces what fed an input, and disconnects on both ends', () => {
    let [wf, a, b] = two();
    wf = connect(wf, a, 0, b, 'model', DEFS.Sampler);
    expect(wf.links.map(linkOf)).toEqual([[1, a, 0, b, 0, 'MODEL']]);
    wf = connect(wf, a, 0, b, 'model', DEFS.Sampler);  // again: the old link goes
    expect(wf.links.map(linkOf)).toEqual([[2, a, 0, b, 0, 'MODEL']]);
    expect(wf.nodes.find(x => x.id === a)!.outputs![0].links).toEqual([2]);
    wf = disconnect(wf, 2);
    expect(wf.links).toEqual([]);
    expect(wf.nodes.find(x => x.id === b)!.inputs![0].link).toBeNull();
    expect(wf.nodes.find(x => x.id === a)!.outputs![0].links).toEqual([]);
  });

  it('a link into a widget makes it an input; removing a node takes its links', () => {
    let [wf, a, b] = two();
    wf = connect(wf, a, 1, b, 'steps', DEFS.Sampler);
    expect(wf.nodes.find(x => x.id === b)!.inputs!.at(-1)).toMatchObject({ name: 'steps', type: 'INT', widget: { name: 'steps' }, link: 1 });
    wf = remove(wf, [a]);
    expect(wf.nodes.map(n => n.id)).toEqual([b]);
    expect(wf.links).toEqual([]);
  });

  it('moves "control after generate" values on after a run, unless fixed or wired', () => {
    let [wf, , b] = two();
    wf = setWidget(wf, b, 0, 5);
    wf = setWidget(wf, b, 1, 'increment');
    expect(afterRun(wf, DEFS, LAYOUT).nodes.find(x => x.id === b)!.widgets_values).toEqual([6, 'increment', 20, 'euler']);
    wf = setWidget(wf, b, 1, 'fixed');
    expect(afterRun(wf, DEFS, LAYOUT).nodes[1]).toBe(wf.nodes[1]);  // unchanged: the same node
    expect(afterRun(wf, DEFS, LAYOUT).nodes.find(x => x.id === b)!.widgets_values).toEqual([5, 'fixed', 20, 'euler']);
    wf = setWidget(wf, b, 1, 'randomize');
    const v = (afterRun(wf, DEFS, LAYOUT).nodes.find(x => x.id === b)!.widgets_values as number[])[0];
    expect(v).toBeGreaterThanOrEqual(0);
    expect(v).toBeLessThanOrEqual(100);
  });

  it('pastes nodes with new ids, the links between them, and with keepInputs those from outside', () => {
    let [wf, a, b] = two();
    wf = connect(wf, a, 0, b, 'model', DEFS.Sampler);
    const [one, ids] = paste(wf, copyOf(wf, [b]), [100, 100]);
    expect(ids).toEqual([3]);
    expect(one.links).toHaveLength(1);  // the outside link stays behind
    const [both] = paste(wf, copyOf(wf, [b]), [100, 100], true);
    expect(both.links.map(linkOf).at(-1)).toEqual([2, a, 0, 3, 0, 'MODEL']);
    expect(both.nodes.find(n => n.id === a)!.outputs![0].links).toEqual([1, 2]);
    const [pair, ids2] = paste(wf, copyOf(wf, [a, b]), [0, 500]);
    expect(pair.links.map(linkOf).at(-1)).toEqual([2, ids2[0], 0, ids2[1], 0, 'MODEL']);
    expect(pair.nodes.find(n => n.id === ids2[1])!.pos).toEqual([400, 500]);
  });

  it('matches types as the page does', () => {
    expect(fits('MODEL', 'MODEL')).toBe(true);
    expect(fits('MODEL', 'CLIP')).toBe(false);
    expect(fits('*', 'CLIP')).toBe(true);
    expect(fits('IMAGE,MASK', 'MASK')).toBe(true);
  });
});

describe('PNG text', () => {
  it('reads tEXt chunks', () => {
    const enc = new TextEncoder(), chunk = (type: string, data: Uint8Array) => {
      const b = new Uint8Array(12 + data.length), dv = new DataView(b.buffer);
      dv.setUint32(0, data.length); b.set(enc.encode(type), 4); b.set(data, 8);
      return b;
    };
    const text = new Uint8Array([...enc.encode('workflow'), 0, ...enc.encode('{"nodes":[]}')]);
    const parts = [new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]), chunk('tEXt', text), chunk('IEND', new Uint8Array())];
    const all = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    parts.reduce((at, p) => { all.set(p, at); return at + p.length; }, 0);
    expect(pngText(all.buffer)).toEqual({ workflow: '{"nodes":[]}' });
  });
});
