import { addTransition, copy, cut, duplicate, freeze, paste, playPause, remove, seek, split, step, toCut, toggleCut, zoom } from './commands';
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
    if (mod && !ev.shiftKey && !ev.altKey) {
      // (words selected on the page are copied as anywhere)
      if (ev.key === 'c' && !String(getSelection() ?? '')) return run(() => copy(e));
      if (ev.key === 'x') return run(() => cut(e));
      if (ev.key === 'v') return run(() => paste(e));
      if (ev.key === 'd') return run(() => duplicate(e));
    }
    if (mod) return;
    switch (ev.key) {
      case ' ': return run(() => playPause(e));
      case 's': case 'S': return run(() => split(e));
      case 'x': case 'X': return run(() => toggleCut(e));
      case 'Escape': if (e.store.get().tool === 'cut') return run(() => toggleCut(e)); return;
      case 'Delete': case 'Backspace': return run(() => remove(e));
      case 't': case 'T': return run(() => addTransition(e));
      case 'f': case 'F': return run(() => freeze(e));
      case 'ArrowLeft': return run(() => step(e, ev.shiftKey ? -10 : -1));
      case 'ArrowRight': return run(() => step(e, ev.shiftKey ? 10 : 1));
      case 'ArrowUp': return run(() => toCut(e, -1));
      case 'ArrowDown': return run(() => toCut(e, 1));
      case 'Home': return run(() => seek(e, 0));
      case 'End': return run(() => seek(e, Infinity));
      case '+': case '=': return run(() => zoom(e, 1.5));
      case '-': return run(() => zoom(e, 1 / 1.5));
    }
  };
}
