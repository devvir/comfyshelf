import { describe, expect, it } from 'vitest';
import { comboOf, readable } from '../shortcuts';

const key = (key: string, more: Partial<KeyboardEvent> = {}) => comboOf({ key, code: '', ctrlKey: false, metaKey: false, altKey: false, shiftKey: false, ...more });

describe('keys as they are kept', () => {
  it('a letter is itself whatever the case, a sign the sign typed', () => {
    expect([key('a'), key('A'), key('A', { shiftKey: true }), key('?', { shiftKey: true }), key('ñ', { code: 'Semicolon' }), key(' ')]).toEqual(['A', 'A', 'Shift+A', '?', 'Ñ', 'Space']);
  });
  it('Cmd is Ctrl, and Alt on a Mac or another alphabet is told by the key', () => {
    expect(key('k', { metaKey: true })).toBe('Ctrl+K');
    expect(key('∑', { altKey: true, code: 'KeyW' })).toBe('Alt+W');
    expect(key('с', { ctrlKey: true, code: 'KeyC' })).toBe('Ctrl+C');
    expect(key('Enter', { ctrlKey: true, shiftKey: true })).toBe('Ctrl+Shift+Enter');
  });
  it('a modifier alone, Esc and Tab are no shortcut', () => {
    expect([key('Shift', { shiftKey: true }), key('Escape'), key('Tab'), key('Dead')]).toEqual([null, null, null, null]);
    expect(key('Tab', { ctrlKey: true })).toBe('Ctrl+Tab');
  });
  it('reads as on the keyboard', () => expect([readable('Ctrl+ArrowLeft'), readable('Alt++'), readable('+')]).toEqual(['Ctrl+←', 'Alt++', '+']));
});
