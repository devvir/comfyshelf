// The side panel's keys: Esc leaves the full screen, then closes the panel; F puts its picture over the whole screen
// and back; + − 0 zoom; a video takes the keys of any player (ui's mediaKey: Space or K, M, Shift+arrows, Home).
// Plain arrows are the gallery's: the next picture, in the panel or full screen alike.
import type { KeysDef } from '../../app/keys';
import { plain } from '../../app/keys';
import { mediaKey } from '../../ui';
import { session } from '../../store/session';
import { closeDetail, toggleFull } from '../gallery/actions';
import { detailZoom } from './zoomRef';

const ZOOM = { '+': 'in', '=': 'in', '-': 'out', '0': 'reset' } as const;

export const keys: KeysDef = {
  order: 20,
  onKey(e) {
    const s = session();
    if (e.key === 'Escape' && s.full) { s.set({ full: false }); return true; }
    if (e.key === 'Escape' && s.detail) { closeDetail(); return true; }
    if (!s.detail) return false;
    if (e.key.toLowerCase() === 'f' && plain(e) && !e.shiftKey) { e.preventDefault(); toggleFull(); return true; }
    const how = ZOOM[e.key as keyof typeof ZOOM], zoom = detailZoom();
    if (how && zoom && plain(e)) { e.preventDefault(); zoom[how](); return true; }
    // a focused button takes Enter and Space, but not one in the picture's own area (Next, just clicked): the video does
    const t = e.target instanceof Element ? e.target : null;
    if ((e.key === ' ' || e.key === 'Enter') && t?.closest('button, a, summary, [role=button]') && !t.closest('[data-viewer]')) return false;
    if (!mediaKey(e, zoom?.video())) return false;
    if (t instanceof HTMLElement && t.closest('[data-viewer] button, [data-viewer] a')) t.blur();
    return true;
  },
};
