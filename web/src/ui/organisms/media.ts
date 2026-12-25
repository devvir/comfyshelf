// What every video player does by keys, for the video on screen: play and pause, sound, a second or a frame back and
// forward, the start. Which keys: the side panel's commands (features/detail/commands.ts).
const seek = (v: HTMLVideoElement, by: number) => { v.currentTime = Math.min(Math.max(0, v.currentTime + by), v.duration || 0); };
export const player = {
  toggle: (v: HTMLVideoElement) => { if (v.paused) void v.play().catch(() => {}); else v.pause(); },
  mute: (v: HTMLVideoElement) => { v.muted = !v.muted; },
  second: (v: HTMLVideoElement, by: 1 | -1) => seek(v, by),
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
