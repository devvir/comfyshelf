// The gallery's keys: arrows move between cards (Shift: select), Ctrl+A selects every card shown, Enter opens the
// side panel, F opens it full screen, Space a new task (a video in the panel takes Space: detail/keys.ts), Delete
// deletes (a queued card: its job cancelled), 1-5 give stars; Esc folds an unfolded stack, then clears the selection;
// PageUp and PageDown step through a stack's layers; Ctrl+arrows turn the page.
import type { KeysDef } from '../../app/keys';
import { known } from '../attributes/api';
import { lookOnly } from '../../api/queries';
import { layersOf } from '../../lib/stack';
import { session } from '../../store/session';
import { ui } from '../../store/ui';
import { deleteImages, newTask, onPicked, openDetail, rate, selectAll, targets, toggleFull, walk } from './actions';
import { turnPage } from './Toolbar';
import { newTab } from './tabs';
import { galleryItems } from './useGallery';

const ARROWS: Record<string, 'left' | 'right' | 'up' | 'down'> = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' };

/** The gallery's layer (one Z value of every stack) up or down; past the ends: all the stacks as they are. */
export function stepLayer(dir: 1 | -1) {
  const u = ui(), layers = layersOf(galleryItems(), u.z);
  if (!layers.length) return;
  const k = u.layer ? layers.indexOf(u.layer) : -1;
  const next = k < 0 ? (dir > 0 ? 0 : layers.length - 1) : k + dir;
  u.set({ layer: next < 0 || next >= layers.length ? null : layers[next] });
}

export const keys: KeysDef = {
  order: 30,
  onKey(e) {
    const s = session(), here = ui().tab === 'gallery', ctrl = e.ctrlKey || e.metaKey;
    if (e.key === 'Escape') {
      if (here && s.stack) { s.set({ stack: null }); return true; }  // an unfolded stack folds
      if (here && s.picked.size) { s.set({ picked: new Set() }); return true; }
      return false;
    }
    if (!here) return false;
    // a new tab. (Ctrl+T and Ctrl+N are the browser's own: a page is never given them.)
    if (e.altKey && !ctrl && !e.shiftKey && e.key.toLowerCase() === 'n') { e.preventDefault(); newTab(); return true; }
    if ((e.key === 'PageUp' || e.key === 'PageDown') && ui().z.length && !s.detail) { e.preventDefault(); stepLayer(e.key === 'PageUp' ? 1 : -1); return true; }
    if (ctrl && !e.altKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) { e.preventDefault(); turnPage(e.key === 'ArrowRight' ? 1 : -1); return true; }
    if (ctrl && !e.altKey && e.key.toLowerCase() === 'a' && !s.detail) { e.preventDefault(); selectAll(); return true; }
    // a job in the side panel (from the live preview) is not a card: the keys leave it; one in the grid (the image
    // being made) is a card like the others
    const d = s.detail, loose = d?.kind === 'task' && !galleryItems().some(x => x.making === d.id);
    if (e.altKey || ctrl || loose) return false;
    const dir = ARROWS[e.key];
    if (dir) {
      if (e.target instanceof Element && e.target.closest('[role=separator]')) return false;  // arrows resize a focused handle
      e.preventDefault();
      if (document.activeElement instanceof HTMLElement && document.activeElement.matches('button, a, summary')) document.activeElement.blur();  // so Enter and Space reach the cards
      walk(dir, e.shiftKey);
      return true;
    }
    // Enter and Space press a focused control; the other keys (stars, Delete, F) stay the gallery's, also just after a
    // button was clicked (a star in the side panel keeps the focus)
    if ((e.key === 'Enter' || e.key === ' ') && e.target instanceof Element && e.target.closest('button, a, summary, [role=button]')) return false;
    const items = galleryItems(), i = items.findIndex(x => x.id === s.current), it = items[i];
    if (e.key === 'Enter' && it && !s.detail) { e.preventDefault(); openDetail(i); return true; }
    if (e.key.toLowerCase() === 'f' && !e.shiftKey && it && !s.detail) { e.preventDefault(); toggleFull(); return true; }  // the panel, full screen
    if (e.key === ' ' && it && !lookOnly()) {  // New task: for the selection when this image is in it (none in a space only looked at)
      e.preventDefault();
      onPicked(s.picked.has(it.id) && s.picked.size > 1 ? items.filter(x => s.picked.has(x.id)) : [it], all => newTask(it, all))();
      return true;
    }
    if (e.key === 'Delete' && targets().length) { e.preventDefault(); const shift = e.shiftKey; onPicked(targets(), all => deleteImages(all, shift))(); return true; }  // Shift: not kept in the trash
    if (/^[1-5]$/.test(e.key) && !e.shiftKey && !lookOnly() && known().some(a => a.id === 'stars')) { e.preventDefault(); rate(+e.key); return true; }
    return false;
  },
};
