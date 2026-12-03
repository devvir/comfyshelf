// The one context menu. Entries: {label, run, danger?, on?} | {h: heading} | '-'.
import { $, esc } from './util.js';

const ctx = $('#ctx');
export const ctxOpen = () => ctx.classList.contains('open');
export function closeCtx() { ctx.classList.remove('open'); }

let shown = [];  // the entries of the open menu
export function showCtx(x, y, entries) {
  shown = entries;
  ctx.innerHTML = entries.map((e, n) => e === '-' ? '<hr>' : e.h ? `<div class="h">${esc(e.h)}</div>` :
    `<button role="menuitem" data-n="${n}" class="${e.danger ? 'danger' : ''}${e.on ? ' on' : ''}" title="${esc(e.title || e.label)}">${e.on ? '● ' : ''}${esc(e.label)}</button>`).join('');
  ctx.onclick = ev => { const b = ev.target.closest('[data-n]'); if (!b) return; closeCtx(); entries[+b.dataset.n].run(ev); };
  ctx.classList.add('open');
  ctx.scrollTop = 0;
  const w = ctx.offsetWidth, h = ctx.offsetHeight;
  ctx.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + 'px';
  ctx.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + 'px';
  (ctx.querySelector('button.on') || ctx.querySelector('button'))?.focus();
}

document.addEventListener('click', e => { if (!e.target.closest('#ctx')) closeCtx(); });
// scrolling away closes it; not a scroll the page does by itself (the selection bar appearing shifts the gallery)
for (const ev of ['wheel', 'touchmove']) document.addEventListener(ev, e => { if (!ctx.contains(e.target)) closeCtx(); }, { passive: true });
window.addEventListener('blur', closeCtx);
ctx.addEventListener('keydown', e => {
  const bs = [...ctx.querySelectorAll('button')], i = bs.indexOf(document.activeElement);
  if (e.key === 'ArrowDown') { e.preventDefault(); bs[(i + 1) % bs.length].focus(); }
  if (e.key === 'ArrowUp') { e.preventDefault(); bs[(i - 1 + bs.length) % bs.length].focus(); }
  if (e.key === 'Escape') closeCtx();
  // Enter with Ctrl or Shift: like a Ctrl/Shift+click (browsers don't click buttons on those)
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey) && document.activeElement?.dataset.n) {
    e.preventDefault(); closeCtx(); shown[+document.activeElement.dataset.n]?.run?.(e);
  }
});

// pick up to max of options, in order (the order matters: the first sorts first); stays open while picking
export function showPicks(x, y, options, chosen, max, onChange, none = false) {
  shown = [];
  let cur = [...chosen];
  const draw = () => {
    ctx.innerHTML = options.map(([v, label], n) => { const k = cur.indexOf(v);
      return `<button role="menuitemcheckbox" aria-checked="${k >= 0}" data-n="${n}" class="${k >= 0 ? 'on' : ''}">${k >= 0 ? `${k + 1} · ` : ''}${esc(label)}</button>`; }).join('')
      + `<div class="h">Up to ${max}; ${none ? 'none' : 'at least one'}</div>`;
  };
  ctx.onclick = ev => {
    const b = ev.target.closest('[data-n]'); if (!b) return;
    ev.stopPropagation();
    const v = options[+b.dataset.n][0], k = cur.indexOf(v);
    if (k >= 0) { if (cur.length > 1 || none) cur.splice(k, 1); else return; }
    else if (cur.length < max) cur.push(v);
    else return;
    draw(); onChange([...cur]);
  };
  draw();
  ctx.classList.add('open');
  const w = ctx.offsetWidth, h = ctx.offsetHeight;
  ctx.style.left = Math.max(8, Math.min(x, innerWidth - w - 8)) + 'px';
  ctx.style.top = Math.max(8, Math.min(y, innerHeight - h - 8)) + 'px';
  ctx.querySelector('button')?.focus();
}
