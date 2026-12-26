import { addTransition, freeze, playPause, remove, split, step, zoom } from './commands';
import type { Editor } from './context';

/** Keys are shortcuts for what the toolbar's buttons do, while the editor is on the page: wherever the focus is, except
 * in a field (typing is never taken) or a dialog over the page (its keys are its own). */
export function keyHandler(e: Editor) {
  return (ev: KeyboardEvent) => {
    const t = ev.target instanceof Element ? ev.target : null;
    if (ev.defaultPrevented || t?.closest('input, select, textarea, [contenteditable="true"], [role="dialog"]')) return;
    const mod = ev.ctrlKey || ev.metaKey;
    const run = (f: () => void) => { ev.preventDefault(); f(); };
    if (mod && ev.key.toLowerCase() === 'z') return run(() => (ev.shiftKey ? e.actions.redo() : e.actions.undo()));
    if (mod && ev.key.toLowerCase() === 'y') return run(() => e.actions.redo());
    if (mod) return;
    switch (ev.key) {
      case ' ': return run(() => playPause(e));
      case 's': case 'S': return run(() => split(e));
      case 'Delete': case 'Backspace': return run(() => remove(e));
      case 't': case 'T': return run(() => addTransition(e));
      case 'f': case 'F': return run(() => freeze(e));
      case 'ArrowLeft': return run(() => step(e, ev.shiftKey ? -10 : -1));
      case 'ArrowRight': return run(() => step(e, ev.shiftKey ? 10 : 1));
      case '+': case '=': return run(() => zoom(e, 1.5));
      case '-': return run(() => zoom(e, 1 / 1.5));
    }
  };
}
