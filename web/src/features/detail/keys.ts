// The side panel's keys: Esc closes it; + − 0 zoom its image.
import type { KeysDef } from '../../app/keys';
import { plain } from '../../app/keys';
import { session } from '../../store/session';
import { closeDetail } from '../gallery/actions';
import { detailZoom } from './zoomRef';

const ZOOM = { '+': 'in', '=': 'in', '-': 'out', '0': 'reset' } as const;

export const keys: KeysDef = {
  order: 20,
  onKey(e) {
    if (e.key === 'Escape' && session().detail) { closeDetail(); return true; }
    const how = ZOOM[e.key as keyof typeof ZOOM], zoom = detailZoom();
    if (how && zoom && plain(e)) { e.preventDefault(); zoom[how](); return true; }
    return false;
  },
};
