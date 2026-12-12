// Keys for the page (windows and menus handle their own). Gallery: arrows move between cards (Shift: select),
// Ctrl+A selects every card shown, Enter opens the side panel, Space a new task, Delete deletes, 1-5 give stars; + − 0 zoom the side panel's
// image; Esc closes the side panel, then clears the selection. Ctrl+F: the tab's own search (find.ts). The live
// preview, just opened or clicked (until something else is): Esc minimises it, Enter shows its job, Space a new task.
import { known } from '../attributes/api';
import { closePreview, previewActive, session, windowOpen } from '../../store/session';
import { newTaskFromRunning, showRunning } from '../preview/comfy';
import { ui } from '../../store/ui';
import { menuOpen } from '../../ui';
import { closeDetail, deleteImages, newTask, openDetail, rate, selectAll, targets, walk } from '../gallery/actions';
import { layersOf } from '../../lib/stack';
import { galleryItems } from '../gallery/useGallery';
import { turnPage } from '../gallery/Toolbar';
import { detailZoom } from '../detail/zoomRef';
import { findInTab } from '../../app/find';

const ARROWS: Record<string, 'left' | 'right' | 'up' | 'down'> = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' };
const typing = (t: EventTarget | null) => t instanceof Element && !!t.closest('input, textarea, select, [contenteditable]');

/** A dropdown (a select's list, a popover) is open: its keys are its own. */
const dropdownOpen = () => [...document.querySelectorAll('.mantine-Popover-dropdown:not([role=tooltip])')].some(e => e.checkVisibility());  // a tooltip (the same markup) takes no keys

/** The gallery's layer (one Z value of every stack) up or down; past the ends: all the stacks as they are. */
export function stepLayer(dir: 1 | -1) {
  const u = ui(), layers = layersOf(galleryItems(), u.z);
  if (!layers.length) return;
  const k = u.layer ? layers.indexOf(u.layer) : -1;
  const next = k < 0 ? (dir > 0 ? 0 : layers.length - 1) : k + dir;
  u.set({ layer: next < 0 || next >= layers.length ? null : layers[next] });
}

function onKey(e: KeyboardEvent) {
  const s = session();
  if (windowOpen() || menuOpen() || dropdownOpen()) return;
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'f' && findInTab()) { e.preventDefault(); return; }  // even while typing elsewhere
  if (typing(e.target)) return;
  if (s.preview.open && s.preview.active) {  // the live preview, just opened or clicked: Esc minimises it, Enter and Space act on its job
    if (e.key === 'Escape') { e.preventDefault(); return closePreview(); }
    if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); return showRunning(); }
    if (e.key === ' ' && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); return newTaskFromRunning(); }
    if (!['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) previewActive(false);  // another key: the page's again
  }
  if (e.key === 'Escape') {
    if (s.detail) return closeDetail();
    if (ui().tab === 'gallery' && s.stack) return s.set({ stack: null });  // an unfolded stack folds
    if (ui().tab === 'gallery' && s.picked.size) return s.set({ picked: new Set() });
    return;
  }
  if ((e.key === 'PageUp' || e.key === 'PageDown') && ui().tab === 'gallery' && ui().z.length && !s.detail) { e.preventDefault(); return stepLayer(e.key === 'PageUp' ? 1 : -1); }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight') && ui().tab === 'gallery') { e.preventDefault(); return turnPage(e.key === 'ArrowRight' ? 1 : -1); }
  const zk = ({ '+': 'in', '=': 'in', '-': 'out', '0': 'reset' } as const)[e.key as '+'], zm = detailZoom();
  if (zk && zm && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); return zm[zk](); }
  if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'a' && ui().tab === 'gallery' && !s.detail) { e.preventDefault(); return selectAll(); }
  // a job in the side panel (from the live preview) is not a card: the keys leave it; one in the grid (the image being
  // made) is a card like the others
  const loose = s.detail?.kind === 'task' && !galleryItems().some(x => x.making === s.detail!.id);
  if (e.altKey || e.ctrlKey || e.metaKey || ui().tab !== 'gallery' || loose) return;
  const dir = ARROWS[e.key];
  if (dir) {
    if (e.target instanceof Element && e.target.closest('[role=separator]')) return;  // arrows resize a focused handle
    e.preventDefault();
    if (document.activeElement instanceof HTMLElement && document.activeElement.matches('button, a, summary')) document.activeElement.blur();  // so Enter and Space reach the cards
    return walk(dir, e.shiftKey);
  }
  if (e.target instanceof Element && e.target.closest('button, a, summary, [role=button]')) return;  // Enter and Space press a focused control
  const items = galleryItems(), i = items.findIndex(x => x.id === s.current), it = items[i];
  if (e.key === 'Enter' && it && !s.detail) { e.preventDefault(); return openDetail(i); }
  if (e.key === ' ' && it) {  // New task: for the selection when this image is in it
    e.preventDefault();
    newTask(it, s.picked.has(it.id) && s.picked.size > 1 ? items.filter(x => s.picked.has(x.id)) : [it]);
    return;
  }
  if (e.key === 'Delete' && targets().length) { e.preventDefault(); return deleteImages(targets()); }
  if (/^[1-5]$/.test(e.key) && !e.shiftKey && known().some(a => a.id === 'stars')) { e.preventDefault(); return rate(+e.key); }
}

// Registered when the page loads, before any window's own listener: an Esc that closes a window is seen
// here while that window is still open, so it doesn't also close the side panel.
window.addEventListener('keydown', onKey, true);
