// Esc in the gallery: folds an unfolded stack, then clears the selection. Its other keys are commands (commands.ts).
import type { KeysDef } from '../../app/keys';
import { session } from '../../store/session';
import { ui } from '../../store/ui';

export const keys: KeysDef = {
  order: 30,
  onKey(e) {
    const s = session();
    if (e.key !== 'Escape' || ui().tab !== 'gallery') return false;
    if (s.stack) { s.set({ stack: null }); return true; }
    if (s.picked.size) { s.set({ picked: new Set() }); return true; }
    return false;
  },
};
