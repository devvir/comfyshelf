// Keyboard: Esc closes the topmost thing. Gallery: arrows move between cards (Shift: select), Enter opens the side panel,
// Space a new task, Delete deletes, 1-5 give stars.
import { $ } from './util.js';
import { st } from './state.js';
import { ctxOpen, closeCtx } from './menu.js';
import { dialogOpen, closeDialog } from './aliases.js';
import { modal, closeModal } from './modal.js';
import { detailOpen, closeDetail, openDetail, detailZoom } from './detail.js';
import { markCards, walk, rate, targets, doAction } from './gallery/cards.js';
import { genOpen, askClose, openGen } from './gen.js';
import { enhOpen, closeEnhance } from './enhance.js';
import { setOpen, closeSettings } from './settings.js';

const ARROWS = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' };

document.addEventListener('keydown', e => {
  if (e.target.matches('input,textarea,select') && e.key !== 'Escape') return;
  if (e.key === 'Escape') {
    if (ctxOpen()) return closeCtx();
    if (dialogOpen()) return closeDialog();
    if (genOpen()) return askClose();
    if (enhOpen()) return closeEnhance();
    if (setOpen()) return closeSettings();
    if (modal.key && !e.target.matches('.ainput')) return closeModal();
    if (detailOpen()) return closeDetail();
    if (st.picked.size) { st.picked.clear(); return markCards(); }
    return;
  }
  const zk = { '+': 'in', '=': 'in', '-': 'out', '0': 'reset' }[e.key], zm = detailZoom();
  if (zk && zm && !e.ctrlKey && !e.metaKey && !e.altKey && !modal.key && !genOpen() && !enhOpen() && !setOpen() && !dialogOpen()) { e.preventDefault(); return zm[zk](); }
  if (e.altKey || e.ctrlKey || e.metaKey || ctxOpen() || modal.key || genOpen() || enhOpen() || setOpen() || dialogOpen() || st.tab !== 'gallery') return;
  if (detailOpen() && $('#detail').dataset.task) return;  // the running task: no cards behind it
  const dir = ARROWS[e.key];
  if (dir) {
    if (e.target.closest('[role=separator]')) return;  // arrows resize a focused handle
    e.preventDefault();
    if (document.activeElement?.matches('button,a,summary')) document.activeElement.blur();  // so Enter and Space reach the cards
    return walk(dir, e.shiftKey);
  }
  if (e.target.matches('button,a,summary')) return;  // Enter and Space press a focused control
  const it = st.items.find(x => x.id === st.selId);
  if (e.key === 'Enter' && it && !detailOpen()) { e.preventDefault(); return openDetail(st.items.indexOf(it)); }
  if (e.key === ' ' && it) { e.preventDefault(); if (it.has_meta) openGen({ image: it.id }); return; }
  if (e.key === 'Delete' && targets().length) { e.preventDefault(); return doAction('delete', targets().map(x => x.id)); }
  if (/^[1-5]$/.test(e.key) && !e.shiftKey) { e.preventDefault(); return rate(+e.key); }
});
