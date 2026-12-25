// The keys of a command: each as a key cap that can be taken off, and + to press others. While it waits for keys the
// + says so, in the room it always has, with the modifiers held so far: nothing moves. Esc, Tab or a click elsewhere
// stops waiting and records nothing. Keys that never arrive (the browser or the system took them: a new tab opened,
// another window came up) stop it too, and onLost says why nothing happened.
import { useEffect, useRef, useState } from 'react';
import { UnstyledButton } from '@mantine/core';
import { comboOf, readable, recording } from '../../lib/shortcuts';
import { IconButton } from '../atoms';
import s from './KeysField.module.css';

const MODIFIERS = ['Control', 'Meta', 'Alt', 'Shift', 'AltGraph'];

export function KeysField({ label, value, note, onAdd, onRemove, onLost }: {
  label: string; value: string[]; note?: (combo: string) => string | undefined /* what to know of these keys */;
  onAdd: (combo: string) => void; onRemove: (combo: string) => void; onLost: () => void }) {
  const [waiting, setWaiting] = useState(false), [held, setHeld] = useState(''), button = useRef<HTMLButtonElement>(null);
  const now = useRef({ onAdd, onLost });
  now.current = { onAdd, onLost };
  useEffect(() => {
    if (!waiting) return;
    recording.on = true;
    let done = '', seen = false, gone = false;  // done: the key that ended it, until it is let go (its repeats and its release are nobody's); seen: a key came down here; gone: no longer waiting
    let late = 0;  // in case its release never comes
    const off = () => { clearTimeout(late); recording.on = false; for (const [t, f] of on) window.removeEventListener(t, f as EventListener, true); };
    const end = () => { setWaiting(false); setHeld(''); };
    const mine = (e: Event) => { e.preventDefault(); e.stopImmediatePropagation(); };
    const holding = (e: KeyboardEvent) => setHeld([(e.ctrlKey || e.metaKey) && 'Ctrl+', e.altKey && 'Alt+', e.shiftKey && 'Shift+'].filter(Boolean).join(''));
    const down = (e: KeyboardEvent) => {
      seen = true;
      if (done) return mine(e);
      if (e.key === 'Tab' && !e.ctrlKey && !e.metaKey && !e.altKey) return end();  // on to the next control, as always
      mine(e);
      if (e.key === 'Escape') { done = e.code || e.key; setHeld(''); setWaiting(false); return; }
      const combo = e.repeat ? null : comboOf(e);
      if (!combo) return holding(e);
      done = e.code || e.key;
      end();
      now.current.onAdd(combo);
    };
    const up = (e: KeyboardEvent) => {
      if (!seen && (e.key === 'Enter' || e.key === ' ')) return;  // the press on + itself
      mine(e);
      if (done) { if (gone && (e.code || e.key) === done) off(); return; }
      holding(e);
      if (!seen && !MODIFIERS.includes(e.key)) { end(); now.current.onLost(); }  // released, but its press never came: taken on the way
    };
    const lost = () => { if (done) return; end(); now.current.onLost(); };
    const away = (e: PointerEvent) => { if (!button.current?.contains(e.target as Node)) end(); };
    const on: [string, unknown][] = [['keydown', down], ['keyup', up], ['blur', lost], ['pointerdown', away]];
    for (const [t, f] of on) window.addEventListener(t, f as EventListener, true);
    // what was pressed is let go before the page takes keys again: a Space released on the button would press it
    return () => { gone = true; if (done) late = window.setTimeout(off, 1500); else off(); };
  }, [waiting]);
  return <span className={s.field}>
    {value.map(k => <span key={k} className={s.one} title={note?.(k)} data-note={!!note?.(k) || undefined}><kbd className={s.keys}>{readable(k)}</kbd>
      <IconButton icon="×" size={18} label={`Remove ${readable(k)} from ${label}`} tip={false} onClick={() => onRemove(k)} /></span>)}
    <UnstyledButton ref={button} className={s.add} data-waiting={waiting || undefined} aria-label={`Add keys to ${label}`} title={waiting ? 'Esc cancels' : 'Add keys'} onClick={() => setWaiting(w => !w)}>
      {waiting ? held ? `${readable(held + '…')}` : 'Press keys…' : '+'}</UnstyledButton>
  </span>;
}
