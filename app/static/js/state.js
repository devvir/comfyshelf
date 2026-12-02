// App state, what of it is remembered, and the filter as query parameters.
export const SHORT = { prompt: 10, model: 6, lora: 6, sampler: 6, scheduler: 6, seed: 6 };  // as the server sends them
export const FIELDS = [['stars', 'Stars'], ['model', 'Model'], ['lora', 'LoRA'], ['steps', 'Steps (S)'], ['cfg', 'CFG'], ['sampler', 'Sampler'], ['scheduler', 'Scheduler'], ['seed', 'Seed (Z)']];
export const LABELS = Object.fromEntries([['prompt', 'Prompt'], ...FIELDS]);
export const AXES = [['prompt', 'prompt'], ['model', 'model'], ['lora', 'LoRA'], ['cfg', 'CFG'], ['steps', 'steps'], ['seed', 'seed'], ['sampler', 'sampler'], ['scheduler', 'scheduler']];
export const SORTS = [['new', 'newest'], ['stars', 'stars'], ['old', 'oldest'], ['seed', 'seed'], ['cfg', 'CFG'], ['steps', 'steps']];

export const st = {
  tab: 'gallery', modelsTab: 'denoisers', openGroups: [],  // Models tab: which family groups are open
  openCats: [],                          // prompt categories shown open, in the sidebar and the All list
  qq: '', qgroup: '', qsort: '', qdesc: false,  // Queue tab: filter, group by, the list's order (not the queue's)
  f: {}, q: '', meta: 'with',            // sidebar filters
  seeds: '',                             // typed seeds and ranges: "2-8,100"
  starsby: '',                           // stars: '' yours else predicted, 'me' yours, 'auto' predicted
  mode: 'gallery',                       // 'gallery' | 'compare'
  x: 'model', y: 'seed',                 // compare: X (rows) across Y (columns, '' = none), as in use now
  axes: {},                              // compare axes per prompt hash ({x, y}); '' = for All (and any prompt not set yet)
  group: '',                             // gallery: group by this ('' = none)
  focus: { gallery: '', compare: null }, // per mode: one exact prompt hash, '' = all, null = not picked yet
  sort: 'new', thumb: 200,
  nav: [],                               // prompts the navigator steps through
  items: [], total: 0, page: 0, selId: null, // selId: the image in the side panel
  facets: null, modalItems: [], modalTotal: 0,
  picked: new Set(), cardAnchor: null,
  side: 300, dw: 980, mw: 340, pvw: 300, // panel sizes
};
const KEEP = ['tab', 'modelsTab', 'openGroups', 'openCats', 'qq', 'qgroup', 'qsort', 'qdesc', 'axes', 'f', 'q', 'meta', 'starsby', 'seeds', 'mode', 'x', 'y', 'group', 'focus', 'sort', 'thumb', 'side', 'dw', 'mw', 'pvw'];
try { const s = JSON.parse(localStorage.getItem('shelf') || '{}'); for (const k of KEEP) if (k in s) st[k] = s[k]; } catch (e) {}
// compare axes: up to 3 fields each (every combination of their values), X and Y never sharing one
export const MAX_AXES = 3;
const axList = v => [...new Set(Array.isArray(v) ? v : v ? [v] : [])].filter(a => AXES.some(([x]) => x === a)).slice(0, MAX_AXES);
st.x = axList(st.x); if (!st.x.length) st.x = ['model'];
st.y = axList(st.y).filter(a => !st.x.includes(a));
if (st.group && !AXES.some(([v]) => v === st.group)) st.group = '';
if (typeof st.focus !== 'object' || !st.focus) st.focus = { gallery: '', compare: null };
if (typeof st.axes !== 'object' || !st.axes) st.axes = {};
if (!st.axes['']) st.axes[''] = { x: st.x, y: st.y };

// compare: each prompt keeps its own axes; All, and a prompt never set, use the general ones
export function useAxes() {
  const a = st.axes[(st.mode === 'compare' && st.focus.compare) || ''] || st.axes[''], x = axList(a.x);
  if (x.length) { st.x = x; st.y = axList(a.y).filter(v => !x.includes(v)); }
}
export function keepAxes() { st.axes[(st.mode === 'compare' && st.focus.compare) || ''] = { x: [...st.x], y: [...st.y] }; }

// the focused prompt of the current mode
export const focus = () => st.focus[st.mode];

export function save() {
  try { localStorage.setItem('shelf', JSON.stringify(Object.fromEntries(KEEP.map(k => [k, st[k]])))); } catch (e) {}
}

// the sidebar filters, search and metadata switch (not the focused prompt)
export function filterParams() {
  const p = new URLSearchParams();
  for (const [k, vs] of Object.entries(st.f)) for (const v of vs) p.append(k, v);
  if (st.q) p.set('q', st.q);
  if (st.meta) p.set('meta', st.meta);
  if (st.starsby) p.set('starsby', st.starsby);
  if (st.seeds) p.set('seeds', st.seeds);
  return p;
}
