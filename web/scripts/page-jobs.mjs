// The jobs ComfyUI's own page makes from workflow files: each file loaded into the page the engine serves, then
// app.graphToPrompt(), as pressing Queue does. For checking app/canvas.py against the page (tools/conformance.py).
//   node scripts/page-jobs.mjs "http://127.0.0.1:8288/?shelf_token=<the key>" <folder of workflow files> <out.json>  (./shelf comfyui prints the address)
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs';
import { join, relative } from 'node:path';
import { chromium } from '@playwright/test';

const [engine, folder, out] = process.argv.slice(2);
const files = [];
const walk = d => { for (const f of readdirSync(d)) { const p = join(d, f); if (statSync(p).isDirectory()) walk(p); else if (f.endsWith('.json')) files.push(p); } };
walk(folder);

const browser = await chromium.launch();
const page = await browser.newPage();
page.on('dialog', d => d.dismiss().catch(() => {}));
await page.goto(engine);
await page.waitForFunction(() => window.app?.graph && window.app?.graphToPrompt, null, { timeout: 120_000 });
await page.waitForTimeout(3000);

const results = {};
for (const f of files.sort()) {
  const name = relative(folder, f);
  let wf;
  try { wf = JSON.parse(readFileSync(f, 'utf8')); } catch { continue; }
  if (!wf || typeof wf !== 'object' || !Array.isArray(wf.nodes)) continue;  // not a workflow file
  try {
    results[name] = { original: wf, ...await Promise.race([
      page.evaluate(async w => {
        await window.app.loadGraphData(w, true, false, null);
        const r = await window.app.graphToPrompt();
        return { output: r.output, workflow: r.workflow };
      }, wf),
      new Promise((_, no) => setTimeout(() => no(new Error('timed out')), 20_000)),
    ]) };
  } catch (e) {
    results[name] = { error: String(e?.message ?? e).slice(0, 300) };
  }
}
// every node type's widgets as the page makes them for a new node (those kept in widgets_values, in order)
const widgets = await page.evaluate(() => {
  const out = {};
  for (const type of Object.keys(window.LiteGraph.registered_node_types)) {
    try {
      const n = window.LiteGraph.createNode(type);
      out[type] = (n?.widgets ?? []).map(w => ({ name: w.name, type: w.type, kept: w.serialize !== false, sent: w.options?.serialize !== false }));
    } catch (e) { out[type] = { error: String(e).slice(0, 200) }; }
  }
  return out;
});
writeFileSync(out, JSON.stringify(results));
writeFileSync(out.replace(/\.json$/, '') + '-widgets.json', JSON.stringify(widgets));
console.log(`${Object.keys(results).length} workflows`);
await browser.close();
