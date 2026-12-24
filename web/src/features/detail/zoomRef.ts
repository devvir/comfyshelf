// The side panel image's zoom, for the keys (+ − 0) and the frame strip. The panel's ref is kept, not the handle it
// held at one moment: the player makes a new handle as it renders, and a new <video> when its source changes.
import type { RefObject } from 'react';
import type { ZoomApi } from '../../ui';
export type { ZoomApi };
let current: RefObject<ZoomApi | null> | null = null;
export const setDetailZoom = (z: RefObject<ZoomApi | null> | null) => { current = z; };
export const detailZoom = () => current?.current ?? null;
