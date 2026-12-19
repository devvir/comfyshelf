// The keys every video player has, for the video on screen: Space or K play and pause, M turns the sound on and off,
// Shift+← and Shift+→ go a second back and forward, Home goes to the start. Plain arrows are left to the page (in a
// gallery they go to the next picture).
export function mediaKey(e: KeyboardEvent, v: HTMLVideoElement | null | undefined): boolean {
  if (!v || e.ctrlKey || e.metaKey || e.altKey) return false;
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
  const seek = (by: number) => { v.currentTime = Math.min(Math.max(0, v.currentTime + by), v.duration || 0); };
  if ((k === ' ' || k === 'k') && !e.shiftKey) { if (v.paused) void v.play().catch(() => {}); else v.pause(); }
  else if (k === 'm' && !e.shiftKey) v.muted = !v.muted;
  else if (e.shiftKey && (k === 'ArrowLeft' || k === 'ArrowRight')) seek(k === 'ArrowLeft' ? -1 : 1);
  else if (k === 'Home' && !e.shiftKey) seek(-Infinity);
  else return false;
  e.preventDefault();
  return true;
}

/** The sound, as it was last left on any video: the next one starts the same (muted until the user turns it on). */
let sound = false;
export const soundOn = () => sound;
export const keepSound = (v: HTMLVideoElement) => { sound = !v.muted; };
