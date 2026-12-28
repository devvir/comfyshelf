// What every video player does by keys, for the video on screen: play and pause, sound, a second or a frame back and
// forward, the start. Which keys: the side panel's commands (features/detail/commands.ts).
const seek = (v: HTMLVideoElement, by: number) => { v.currentTime = Math.min(Math.max(0, v.currentTime + by), v.duration || 0); };
export const player = {
  toggle: (v: HTMLVideoElement) => { if (v.paused) void v.play().catch(() => {}); else v.pause(); },
  mute: (v: HTMLVideoElement) => { v.muted = !v.muted; },
  second: (v: HTMLVideoElement, by: 1 | -1) => seek(v, by),
  seconds: (v: HTMLVideoElement, by: number) => seek(v, by),
  start: (v: HTMLVideoElement) => seek(v, -Infinity),
};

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

// Seconds loaded before it starts (the whole of a shorter one). Half a second: enough for the first frames to be there
// when the clock starts, which is what this is for. It was two, and over a slow connection two seconds of a video are
// megabytes: nothing moved for a long while. What stops for want of data after that waits, as any video does.
const AHEAD = 0.5;
const PATIENCE = 3000;  // a browser that loads no more until it is played (saving data)
const LATE = 0.2;  // seconds in: the first frame shown was not the first one
type Framed = { mediaTime: number };

/** A video played from its first frame, once its start has loaded. The browser's own autoplay starts the clock while
 *  there is nothing to show yet: the small picture stays, and the video turns up halfway through. Touched before it
 *  starts, it is left alone. Returns what calls it off. */
export function playFromStart(v: HTMLVideoElement): () => void {
  const LOADS = ['loadeddata', 'progress', 'canplay', 'canplaythrough', 'suspend'], TOUCHED = ['play', 'seeking'];
  let frame = 0;
  const off = () => { LOADS.forEach(e => v.removeEventListener(e, look)); TOUCHED.forEach(e => v.removeEventListener(e, off)); clearTimeout(late); };
  const start = () => {
    off();
    // all the same shown late (a slow decoder): again from the start, now that it is running
    if ('requestVideoFrameCallback' in v) frame = v.requestVideoFrameCallback((_now: number, f: Framed) => { if (f.mediaTime > LATE && v.currentTime < v.duration) v.currentTime = 0; });
    void v.play().catch(() => {});  // refused by the browser: it waits for its play button
  };
  const look = (e?: Event) => {
    if (v.readyState < 2) return;
    const ahead = v.buffered.length ? v.buffered.end(0) : 0;
    if (v.readyState === 4 || ahead >= Math.min(AHEAD, v.duration || AHEAD) - 0.05 || e?.type === 'suspend' && v.readyState >= 3) start();
  };
  const late = setTimeout(start, PATIENCE);
  LOADS.forEach(e => v.addEventListener(e, look)); TOUCHED.forEach(e => v.addEventListener(e, off));
  look();
  return () => { off(); if (frame) v.cancelVideoFrameCallback?.(frame); };
}
