import { describe, expect, it, vi } from 'vitest';
import { dispatch, gathered, onEvent, type ServerEvent } from '../events';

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
});
