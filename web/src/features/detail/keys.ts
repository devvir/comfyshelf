// Esc in the side panel: leaves the full screen, then closes the panel. Its other keys are commands (commands.ts).
import type { KeysDef } from '../../app/keys';
import { session } from '../../store/session';
import { closeDetail } from '../gallery/actions';

export const keys: KeysDef = {
  order: 20,
  onKey(e) {
    const s = session();
    if (e.key !== 'Escape') return false;
    if (s.full) { s.set({ full: false }); return true; }
    if (s.detail) { closeDetail(); return true; }
    return false;
  },
};
