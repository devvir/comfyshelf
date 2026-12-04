// The canvas lays out a node's widgets as ComfyUI's page does: checked for every node type with a dynamic combo
// (the others come from the server, checked there: tests/test_canvas.py) against the page's own (CI's record).
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { describe, expect, it } from 'vitest';
import { DYNAMIC_COMBO, inputSpecs, layoutOf, socketsOf, specType, type NodeDef } from '../doc';

const fixture = (f: string) => JSON.parse(gunzipSync(readFileSync(resolve(process.cwd(), '../tests/fixtures', f))).toString());
const DEFS: Record<string, NodeDef> = fixture('engine_object_info.json.gz');
const PAGE: Record<string, [string, string, boolean, boolean][]> = fixture('page_widgets.json.gz');

describe('widget layouts', () => {
  it('a dynamic combo lays out its choice, as the page does', () => {
    const dynamic = Object.keys(DEFS).filter(t => PAGE[t] && inputSpecs(DEFS[t]).some(([, s]) => specType(s) === DYNAMIC_COMBO));
    expect(dynamic.length).toBeGreaterThan(100);
    const wrong = dynamic.filter(t => {
      const theirs = PAGE[t].filter(w => w[2]).map(w => w[0]);
      return JSON.stringify(layoutOf(DEFS[t], null, []).map(w => w.name)) !== JSON.stringify(theirs);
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
