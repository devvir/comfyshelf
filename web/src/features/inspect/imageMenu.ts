import type { ImageAction } from '../../app/imageMenu';
import { things } from '../../lib/format';
import { session } from '../../store/session';

export const imageMenu: ImageAction[] = [{
  id: 'inspect', label: 'Inspect', keys: ['I'], order: 10,
  entry: (it, picked) => ({ label: picked.length > 1 && picked.includes(it) ? `Inspect ${things(picked)}...` : 'Inspect...', title: 'Look for flaws',
    run: () => session().set({ inspect: { it, sel: picked } }) }),
}];
