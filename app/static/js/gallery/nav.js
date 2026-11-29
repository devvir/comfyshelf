// The prompt navigator: ‹ abcd1234 (4/18) › over the exact prompts in the filters.
// Gallery: "All" plus every prompt. Compare: "All" plus the prompts with 2+ X values.
import { esc } from '../util.js';
import { st, focus } from '../state.js';
import { showCtx } from '../menu.js';
import { axisLabel } from './render.js';

const stops = () => ['', ...st.nav.map(p => p.hash)];
export const current = () => st.nav.find(p => p.hash === focus());

export function navHtml() {
  const N = st.nav.length, p = current();
  const label = p ? `${esc(p.hash.slice(0, 8))} <small>(${st.nav.indexOf(p) + 1}/${N})</small>` : `All <small>(${N})</small>`;
  const tip = p ? `${p.alias ? p.alias + ' · ' : ''}${p.count} images${st.mode === 'compare' ? ` · ${p.span} ${axisLabel(st.x)}` : ''}` : 'All prompts';
  const one = stops().length < 2 ? 'disabled' : '';
  return `<span class="pnav"><button data-step="-1" ${one} aria-label="Previous prompt" title="Previous prompt">‹</button>
    <button class="cur" data-navlist title="${esc(tip)}">${label}</button>
    <button data-step="1" ${one} aria-label="Next prompt" title="Next prompt">›</button>
    ${p ? `<button class="icon" data-allhash title="All prompts" aria-label="All prompts">↺</button><button class="icon" data-copyhash title="Copy hash">⧉</button><button class="ghost" data-filterhash>Filter by this prompt</button>` : ''}</span>`;
}

// the focus after one step (wraps around)
export function stepped(d) {
  const s = stops(), i = Math.max(0, s.indexOf(focus()));
  return s[(i + d + s.length) % s.length] ?? '';
}

export function showList(anchorEl, pick) {
  const r = anchorEl.getBoundingClientRect(), cmp = st.mode === 'compare';
  const E = st.nav.map(p => ({ label: `${p.hash.slice(0, 8)}${p.alias ? ' · ' + p.alias : ''} · ${p.count}${cmp ? ` · ${p.span} ${axisLabel(st.x)}` : ''}`,
    on: p.hash === focus(), run: () => pick(p.hash) }));
  E.unshift({ label: `All (${st.nav.length})`, on: !focus(), run: () => pick('') });
  showCtx(r.left, r.bottom + 4, E);
}
