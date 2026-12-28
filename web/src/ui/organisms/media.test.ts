import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { playFromStart } from './media';

/** As much of a video as playing it from the start asks for. */
class Video extends EventTarget {
  readyState = 0; duration = 5; loaded = 0; at = 0; plays = 0; shown: ((now: number, f: { mediaTime: number }) => void) | null = null;
  buffered = { get length() { return 1; }, end: () => this.loaded };
  get currentTime() { return this.at; }
  set currentTime(t: number) { this.at = t; this.dispatchEvent(new Event('seeking')); }
  play() { this.plays++; this.dispatchEvent(new Event('play')); return Promise.resolve(); }
  requestVideoFrameCallback(f: typeof this.shown) { this.shown = f; return 1; }
  cancelVideoFrameCallback() { this.shown = null; }
  now(state: number, loaded: number, event = 'progress') { this.readyState = state; this.loaded = loaded; this.dispatchEvent(new Event(event)); }
}
const started = (v = new Video()) => ({ v, off: playFromStart(v as unknown as HTMLVideoElement) });

describe('playFromStart', () => {
  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it('waits for the start of the video', () => {
    const { v } = started();
    v.now(1, 0, 'loadeddata'); v.now(3, 0.2, 'canplay');
    expect(v.plays).toBe(0);
    v.now(3, 0.6);  // half a second of it: not two, which over a slow connection was a long while of nothing
    expect(v.plays).toBe(1);
    v.now(4, 5, 'canplaythrough');
    expect(v.plays).toBe(1);
  });
  it('one already loaded starts at once, and a short one once it is whole', () => {
    const whole = new Video(); whole.readyState = 4;
    expect(started(whole).v.plays).toBe(1);
    const { v } = started(); v.duration = 1;
    v.now(3, 1);
    expect(v.plays).toBe(1);
  });
  it('shown late all the same: again from the start', () => {
    const { v } = started();
    v.now(4, 5); v.at = 2.5;
    v.shown!(0, { mediaTime: 2.5 });
    expect(v.at).toBe(0);
  });
  it('played or moved by hand, or gone, it is left alone', () => {
    const a = started().v; a.currentTime = 3; a.now(4, 5);
    const { v, off } = started(); off(); v.now(4, 5);
    vi.advanceTimersByTime(60_000);
    expect([a.plays, v.plays, a.at]).toEqual([0, 0, 3]);
  });
  it('a browser that loads no more until it plays is not waited for', () => {
    const a = started().v; a.now(3, 0.3, 'suspend');
    const { v } = started(); v.now(1, 0, 'suspend');
    expect([a.plays, v.plays]).toEqual([1, 0]);
    vi.advanceTimersByTime(3000);
    expect(v.plays).toBe(1);
  });
});
