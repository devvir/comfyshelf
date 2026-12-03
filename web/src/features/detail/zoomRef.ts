// The side panel image's zoom, for the keys (+ − 0).
import type { ZoomApi } from '../../ui';
export type { ZoomApi };
let current: ZoomApi | null = null;
export const setDetailZoom = (z: ZoomApi | null) => { current = z; };
export const detailZoom = () => current;
