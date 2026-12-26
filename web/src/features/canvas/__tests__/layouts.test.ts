// The canvas lays out a node's widgets as ComfyUI's page does: checked for every node type with a dynamic combo
// (the others come from the server, checked there: tests/test_canvas.py) against the page's own (CI's record).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { add, DYNAMIC_COMBO, empty, inputSpecs, layoutOf, socketsOf, specType, tellsApart, type CanvasWidget, type NodeDef } from '../doc';

const fixture = (f: string) => JSON.parse(gunzipSync(readFileSync(resolve(process.cwd(), '../tests/fixtures', f))).toString());
const DEFS: Record<string, NodeDef> = fixture('engine_object_info.json.gz');
const PAGE: Record<string, [string, string, boolean, boolean][]> = fixture('page_widgets.json.gz');

describe('widget layouts', () => {
  it('a dynamic combo lays out its choice, as the page does', () => {
    const dynamic = Object.keys(DEFS).filter(t => PAGE[t] && inputSpecs(DEFS[t]).some(([, s]) => specType(s) === DYNAMIC_COMBO));
    expect(dynamic.length).toBeGreaterThan(100);
    const wrong = dynamic.filter(t => {
      const theirs = PAGE[t].filter(w => w[2]).map(w => w[0]);
      return JSON.stringify(layoutOf(DEFS[t], null, [], undefined).map(w => w.name)) !== JSON.stringify(theirs);
    });
    const own = JSON.parse(readFileSync(resolve(process.cwd(), '../app/page_widgets.json'), 'utf8'));  // made by the page's own code: the server says
    expect(wrong.filter(t => !own[t])).toEqual([]);
  });

  it("a choice's own sockets come with it", () => {
    const d = DEFS.ResizeImageMaskNode;
    const keys = (inputSpecs(d).find(([n]) => n === 'resize_type')![1][1] as { options: { key: string }[] }).options.map(o => o.key);
    const names = keys.map(k => socketsOf(d, [k], []).map(s => s.name).join());
    expect(names[0]).toContain('input');
    expect(new Set(names).size).toBeGreaterThan(1);  // some choices bring their own inputs
  });
});

describe('a node of somebody else\'s pack', () => {
  // its page code makes the field "pad": a type only the pack knows
  const D: NodeDef = {
    name: 'Pad', output: ['STRING'], input_order: { required: ['before', 'pad', 'after'], optional: ['a'] },
    input: { required: { before: ['INT', { default: 1 }], pad: ['PAD', { default: { x: 0.5 } }], after: ['INT', { default: 2 }] }, optional: { a: ['STRING', { forceInput: true }] } },
  } as unknown as NodeDef;
  const w = (name: string, own?: boolean) => ({ name, input: name, prompt: true, ...(own && { own }) }) as unknown as CanvasWidget;
  const BASE = [w('before'), w('pad', true), w('after')];

  it('its own field is shown at its place, and the others keep theirs', () => {
    const values = [11, { x: 0.1 }, 22], sockets = [{ name: 'a', type: 'STRING', link: null }];
    expect(layoutOf(D, values, BASE, sockets).map(x => [x.name, !!x.own])).toEqual([['before', false], ['pad', true], ['after', false]]);
    expect(layoutOf(D, [11, 22], BASE, [{ name: 'pad', type: 'PAD', link: null }, ...sockets]).map(x => x.name)).toEqual(['before', 'after']);  // wired: a socket
    const odd = [11, 1, 2, 3, 22];  // more than anybody can name
    expect(tellsApart(layoutOf(D, odd, BASE, sockets), odd)).toBe(false);
    expect(tellsApart(layoutOf(D, values, BASE, sockets), values)).toBe(true);
  });

  it('a new one has a value for each field', () => {
    const [wf] = add(empty(), 'Pad', D, BASE, [0, 0]);
    expect(wf.nodes[0].widgets_values).toEqual([1, { x: 0.5 }, 2]);
    expect(wf.nodes[0].inputs!.map(x => x.name)).toEqual(['a']);
  });
});

it('every node there is can be added, with a value for each of its fields', () => {
  const wrong: string[] = [];
  for (const [t, d] of Object.entries(DEFS)) {
    const base = (PAGE[t] ?? []).map(([name, , sent]) => ({ name, input: sent ? name : null, prompt: sent }) as unknown as CanvasWidget);
    const dynamic = inputSpecs(d).some(([, s]) => specType(s) === DYNAMIC_COMBO);
    try {
      const [wf] = add(empty(), t, d, base, [0, 0]);
      const values = wf.nodes[0].widgets_values as unknown[];
      if (values.length !== (dynamic ? layoutOf(d, values, base, wf.nodes[0].inputs).length : base.length)) wrong.push(t);
    } catch { wrong.push(t); }
  }
  expect(wrong).toEqual([]);
});
