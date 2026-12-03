// The side panel image's zoom, for the keys (+ − 0).
export interface ZoomApi { in: () => void; out: () => void; reset: () => void }
let current: ZoomApi | null = null;
export const setDetailZoom = (z: ZoomApi | null) => { current = z; };
export const detailZoom = () => current;
