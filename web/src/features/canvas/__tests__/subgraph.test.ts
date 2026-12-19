import { describe, expect, it } from 'vitest';
import { add, connect, empty, linkOf, SUB_IN, SUB_OUT, type CanvasWidget, type NodeDef, type Workflow } from '../doc';
import { addIO, definitions, graphAt, instancesAfterRun, removeIO, swapValue, toSubgraph, unpack } from '../subgraph';

const DEFS: Record<string, NodeDef> = {
  Src: { name: 'Src', output: ['MODEL'] },
  Mid: { name: 'Mid', input_order: { required: ['model', 'seed'] }, input: { required: { model: ['MODEL'], seed: ['INT', { default: 3 }] } }, output: ['LATENT'] },
  Out: { name: 'Out', input: { required: { latent: ['LATENT'] } } },
};
const L: Record<string, CanvasWidget[]> = { Src: [], Mid: [{ name: 'seed', input: 'seed', prompt: true }], Out: [] };

function chain(): Workflow {
  let wf = empty(), a: number, b: number, c: number;
  [wf, a] = add(wf, 'Src', DEFS.Src, L.Src, [0, 0]);
  [wf, b] = add(wf, 'Mid', DEFS.Mid, L.Mid, [400, 0]);
  [wf, c] = add(wf, 'Out', DEFS.Out, L.Out, [800, 0]);
  wf = connect(wf, a, 0, b, 'model', DEFS.Mid);
  return connect(wf, b, 0, c, 'latent', DEFS.Out);
}

describe('subgraphs', () => {
  it('turns nodes into a subgraph: links across its edge become its inputs and outputs', () => {
    const [wf, inst] = toSubgraph(chain(), [], [2])!;
    const def = [...definitions(wf).values()][0];
    expect(def.inputs!.map(x => [x.name, x.type])).toEqual([['model', 'MODEL']]);
    expect(def.outputs!.map(x => [x.name, x.type])).toEqual([['LATENT', 'LATENT']]);
    expect(def.links.every(l => !Array.isArray(l))).toBe(true);  // kept as ComfyUI keeps a subgraph's links
    expect(def.links.map(linkOf).map(l => [l[1], l[3]])).toEqual([[SUB_IN, 2], [2, SUB_OUT]]);
    expect(wf.nodes.map(n => n.type)).toEqual(['Src', 'Out', def.id]);
    expect(wf.links.map(linkOf).map(l => [l[1], l[2], l[3], l[4]])).toEqual(expect.arrayContaining([[1, 0, inst, 0], [inst, 0, 3, 0]]));
    expect(wf.links).toHaveLength(2);
    expect(graphAt(wf, [inst])).toBe(def);
  });

  it('a new input is on every instance, with a widget value when it sets a widget; removing it undoes both', () => {
    const [wf0, inst] = toSubgraph(chain(), [], [2])!;
    const id = [...definitions(wf0).keys()][0];
    const [wf1, k] = addIO(wf0, id, 'inputs', 'seed', 'INT', { value: 9 });
    expect(k).toBe(1);
    const n = wf1.nodes.find(x => x.id === inst)!;
    expect(n.inputs!.at(-1)).toMatchObject({ name: 'seed', widget: { name: 'seed' } });
    expect(n.widgets_values).toEqual([9]);
    const wf2 = removeIO(wf1, id, 'inputs', 0);  // the model input: its outer link and inner link go
    expect(wf2.nodes.find(x => x.id === inst)!.inputs!.map(i => i.name)).toEqual(['seed']);
    expect(wf2.links.map(linkOf).some(l => l[3] === inst)).toBe(false);
    expect(definitions(wf2).get(id)!.links.map(linkOf).some(l => l[1] === SUB_IN)).toBe(false);
  });

  it('unpacks an instance back into its nodes, its values put back where they came from', () => {
    const [wf0, inst] = toSubgraph(chain(), [], [2])!;
    const id = [...definitions(wf0).keys()][0];
    const [wf1] = addIO(wf0, id, 'inputs', 'seed', 'INT', { value: 9 });
    const g = graphAt(wf1, [inst])!, mid = g.nodes[0];
    const inner = { ...g, links: [...g.links, { id: 99, origin_id: SUB_IN, origin_slot: 1, target_id: mid.id, target_slot: 1, type: 'INT' }],
      nodes: [{ ...mid, inputs: [...mid.inputs!, { name: 'seed', type: 'INT', widget: { name: 'seed' }, link: 99 }] }] };
    const wf2 = { ...wf1, definitions: { subgraphs: [inner] } };
    const [wf3, made] = unpack(wf2, [], inst, (n, name) => L[n.type].findIndex(w => w.input === name))!;
    expect(wf3.definitions!.subgraphs).toEqual([]);
    const m = wf3.nodes.find(n => n.id === made[0])!;
    expect(m.type).toBe('Mid');
    expect(m.widgets_values).toEqual([9]);
    expect(wf3.links.map(linkOf).map(l => [l[1], l[3]]).sort()).toEqual([[1, made[0]], [made[0], 3]].sort());
  });
});

describe('instancesAfterRun', () => {
  it("a seed set from outside a subgraph follows its control after a run, as the node's own would", () => {
    const D = { ...DEFS, Mid: { ...DEFS.Mid, input: { required: { model: ['MODEL'], seed: ['INT', { default: 3, control_after_generate: true }] } } } } as Record<string, NodeDef>;
    const [wf0, inst] = toSubgraph(chain(), [], [2])!;
    const id = [...definitions(wf0).keys()][0];
    const [wf1] = addIO(wf0, id, 'inputs', 'seed', 'INT', { value: 9 });
    const g = graphAt(wf1, [inst])!, mid = g.nodes[0];
    const inner = { ...g, links: [...g.links, { id: 99, origin_id: SUB_IN, origin_slot: 1, target_id: mid.id, target_slot: 1, type: 'INT' }],
      nodes: [{ ...mid, widgets_values: [3, 'increment'], inputs: [...mid.inputs!, { name: 'seed', type: 'INT', widget: { name: 'seed' }, link: 99 }] }] };
    const wf2 = { ...wf1, definitions: { subgraphs: [inner] } };
    const LC = { ...L, Mid: [...L.Mid, { name: 'control_after_generate', input: null, prompt: false, control_of: 'seed' }] } as Record<string, CanvasWidget[]>;  // as the server lays it out
    const after = instancesAfterRun(wf2, D, LC);
    expect(after.nodes.find(n => n.id === inst)!.widgets_values).toEqual([10]);
    const fixed = { ...wf2, definitions: { subgraphs: [{ ...inner, nodes: [{ ...inner.nodes[0], widgets_values: [3, 'fixed'] }] }] } };
    expect(instancesAfterRun(fixed, D, LC)).toBe(fixed);  // nothing to change: the same workflow
  });
});

describe('swapValue', () => {
  it('swaps a model everywhere it is used, subgraphs included', () => {
    const node = (id: number, v: string) => ({ id, type: 'CheckpointLoaderSimple', pos: [0, 0], size: [100, 50], flags: {}, order: 0, mode: 0,
      inputs: [], outputs: [], properties: {}, widgets_values: [v] });
    const wf = { ...empty(), nodes: [node(1, 'a.safetensors'), node(2, 'b.safetensors')],
      definitions: { subgraphs: [{ ...empty(), id: 'sub', nodes: [node(3, 'a.safetensors')] }] } } as unknown as Workflow;
    const out = swapValue(wf, 'a.safetensors', 'c.safetensors');
    expect(out.nodes.map(n => n.widgets_values)).toEqual([['c.safetensors'], ['b.safetensors']]);
    expect(definitions(out).get('sub')!.nodes[0].widgets_values).toEqual(['c.safetensors']);
  });
});
