import { describe, expect, it, vi } from 'vitest';
import { dispatch, gathered, onEvent, spaced, type ServerEvent } from '../events';

const ev = (name: string, mine = false): ServerEvent => ({ name, profile: 0, data: {}, at: 0, mine });

describe('the page\'s events', () => {
  it('reach their listeners until they stop; one failing spoils nothing for the others', () => {
    const heard: string[] = [];
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => {});
    const a = onEvent(['image.arrived', 'image.gone'], e => heard.push(`a ${e.name}`));
    const b = onEvent('image.arrived', () => { throw new Error('a listener with a bug'); });
    const c = onEvent('image.arrived', e => heard.push(`c ${e.name}`));
    dispatch(ev('image.arrived'));
    dispatch(ev('image.gone'));
    a(); b(); c();
    dispatch(ev('image.arrived'));
    expect(heard).toEqual(['a image.arrived', 'c image.arrived', 'a image.gone']);
    quiet.mockRestore();
  });

  it('many at once, one reaction', () => {
    vi.useFakeTimers();
    const fn = vi.fn(), once = gathered(fn, 100);
    once(); once(); once();
    vi.advanceTimersByTime(99);
    expect(fn).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);
    expect(fn).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });

  it('a steady stream of events refreshes every few seconds, not on every event, and the last is never lost', () => {
    vi.useFakeTimers();
    const fn = vi.fn(), once = gathered(fn, 100, 1000);
    for (let i = 0; i < 20; i++) { once(); vi.advanceTimersByTime(250); }  // four events a second for five seconds
    expect(fn.mock.calls.length).toBeGreaterThanOrEqual(4);
    expect(fn.mock.calls.length).toBeLessThanOrEqual(6);
    const n = fn.mock.calls.length;
    vi.advanceTimersByTime(1000);
    expect(fn).toHaveBeenCalledTimes(n + 1);  // the last one's reaction
    vi.advanceTimersByTime(5000);
    expect(fn).toHaveBeenCalledTimes(n + 1);
    once();
    vi.advanceTimersByTime(100);
    expect(fn).toHaveBeenCalledTimes(n + 2);  // after a quiet spell, a lone event shows at once
    const slow = vi.fn(), calm = spaced(slow, 1000);
    calm(); calm(); calm();
    expect(slow).toHaveBeenCalledTimes(1);  // at once
    vi.advanceTimersByTime(999);
    expect(slow).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(1);
    expect(slow).toHaveBeenCalledTimes(2);  // the ones meanwhile, once
    vi.advanceTimersByTime(5000);
    expect(slow).toHaveBeenCalledTimes(2);
    vi.useRealTimers();
  });
});
