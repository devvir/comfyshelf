// The keys every video player has, for the video on screen: Space or K play and pause, M turns the sound on and off,
// Shift+← and Shift+→ go a second back and forward, , and . a frame back and forward (paused), Home goes to the
// start. Plain arrows are left to the page (in a gallery they go to the next picture). fps: the video's frame rate.
export function mediaKey(e: KeyboardEvent, v: HTMLVideoElement | null | undefined, fps?: number | null): boolean {
  if (!v || e.ctrlKey || e.metaKey || e.altKey) return false;
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  const seek = (by: number) => { v.currentTime = Math.min(Math.max(0, v.currentTime + by), v.duration || 0); };
  if ((k === ' ' || k === 'k') && !e.shiftKey) { if (v.paused) void v.play().catch(() => {}); else v.pause(); }
  else if (k === 'm' && !e.shiftKey) v.muted = !v.muted;
  else if (e.shiftKey && (k === 'ArrowLeft' || k === 'ArrowRight')) seek(k === 'ArrowLeft' ? -1 : 1);
  else if ((k === ',' || k === '.') && fps) stepFrame(v, fps, k === ',' ? -1 : 1);
  else if (k === 'Home' && !e.shiftKey) seek(-Infinity);
  else return false;
  e.preventDefault();
  return true;
}

/** One frame back or forward, paused: to stop on the exact frame. The time lands in the middle of the frame, so
 * the browser shows that one and not its neighbour. */
export function stepFrame(v: HTMLVideoElement, fps: number, by: number) {
  v.pause();
  const n = Math.round(v.currentTime * fps - 0.5) + by, last = Math.max(0, Math.round((v.duration || 0) * fps) - 1);
  v.currentTime = (Math.min(Math.max(0, n), last) + 0.5) / fps;
}
/** The frame shown (counted from 0), at this frame rate. */
export const frameAt = (t: number, fps: number) => Math.max(0, Math.round(t * fps - 0.5));

/** The sound, as it was last left on any video: the next one starts the same (muted until the user turns it on). */
let sound = false;
export const soundOn = () => sound;
export const keepSound = (v: HTMLVideoElement) => { sound = !v.muted; };
