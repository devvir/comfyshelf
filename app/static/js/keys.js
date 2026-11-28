// Keyboard: Esc closes the topmost thing; arrows move between images while the side panel is open.
import { $ } from './util.js';
import { st } from './state.js';
import { ctxOpen, closeCtx } from './menu.js';
import { dialogOpen, closeDialog } from './aliases.js';
import { genOpen, closeGen } from './gen.js';
import { modal, closeModal } from './modal.js';
import { detailOpen, closeDetail, step, detailZoom } from './detail.js';
import { markCards } from './gallery/cards.js';

const ARROWS = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' };

document.addEventListener('keydown', e => {
  if (e.target.matches('input,textarea,select') && e.key !== 'Escape') return;
  if (e.key === 'Escape') {
    if (ctxOpen()) return closeCtx();
    if (dialogOpen()) return closeDialog();
    if (genOpen()) return closeGen();
    if (modal.key && !e.target.matches('.ainput')) return closeModal();
    if (detailOpen()) return closeDetail();
    if (st.picked.size) { st.picked.clear(); return markCards(); }
    return;
  }
  const zk = { '+': 'in', '=': 'in', '-': 'out', '0': 'reset' }[e.key], zm = detailZoom();
  if (zk && zm && !e.ctrlKey && !e.metaKey && !e.altKey && !modal.key && !genOpen() && !dialogOpen()) { e.preventDefault(); return zm[zk](); }
  const dir = ARROWS[e.key];
  if (!dir || e.altKey || e.ctrlKey || e.metaKey || ctxOpen() || modal.key || genOpen() || dialogOpen()) return;
  if (!detailOpen() || $('#detail').dataset.task || st.tab !== 'gallery') return;
  if (e.target.closest('[role=separator]')) return;  // arrows resize a focused handle
  e.preventDefault();
  step(dir);
});
