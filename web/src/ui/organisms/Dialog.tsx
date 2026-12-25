// A window over the page. With a title, it lays out its own header and body; without one, its content does
// (DialogHeader, DialogBody), for a window whose title comes from what it loads. QueueFooter: the status, Close
// and Queue (Ctrl+Enter queues at the end, Shift+Enter at the top; Esc: onEscape, unless a list is open).
// useDirty: a window whose form was changed asks before it closes (a click outside, Esc, its X, Close).
import { menuOpen } from './ContextMenu';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef } from 'react';
import { Modal, Text } from '@mantine/core';
import { Button, IconButton } from '../atoms';
import { HeldContext } from './Held';
import { QueueButton } from '../molecules';
import { asking, useOverlay } from './overlay';
import { ask } from './Confirm';
import { pressed, recording } from '../../lib/shortcuts';
import { usePhone } from '../phone';
import s from './Dialog.module.css';

export interface DialogProps {
  opened: boolean;
  onClose: () => void;
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  size?: number | string;
  fullScreen?: boolean;
  /** Above every other window (a question asked from one). */
  onTop?: boolean;
  flush?: boolean;            // the content lays itself out (a sidebar layout; DialogBody and a footer)
  closeOnEscape?: boolean;    // false: the content handles Esc (to ask first)
  children: React.ReactNode;
}

// the windows open, in the order they opened: Esc closes the last one only (one window opened from another, such as
// Settings from a notice, leaves the first one where it was), and the last one opened is drawn over the others
const stack: symbol[] = [];
const BASE_Z = 200, ON_TOP_Z = 400;  // Mantine's own for a window; a question asked from one, over every window
// a list was open when the key was pressed: Esc closes the list, not the window it is in. Looked at before anything
// else hears the key: the list may have closed by the time the window does. A menu closed already and still fading
// out (the one the window was opened from) is not open, and does not take the key
let listWasOpen = false;
window.addEventListener('keydown', () => { listWasOpen = [...document.querySelectorAll('.mantine-Popover-dropdown')].some(x => x.checkVisibility() && (menuOpen() || !x.hasAttribute('data-context-menu'))); }, true);

/** Esc closes the window while it is the last one opened. Returns whether it is. */
function useEscape(opened: boolean, enabled: boolean, onClose: () => void): () => boolean {
  const mine = useRef<symbol | null>(null), close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!opened) return;
    const me = Symbol('window');
    stack.push(me);
    mine.current = me;
    const key = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || stack[stack.length - 1] !== me || !enabled || listWasOpen) return;  // a question asked from a window is the last one opened
      e.preventDefault();
      close.current();
    };
    window.addEventListener('keydown', key);
    return () => { window.removeEventListener('keydown', key); stack.splice(stack.indexOf(me), 1); mine.current = null; };
  }, [opened, enabled]);
  return useCallback(() => mine.current !== null && stack[stack.length - 1] === mine.current, []);
}

// the window's form, changed and not yet queued or saved: closing it asks first
interface Guard { dirty: React.MutableRefObject<boolean>; guard: (close: () => void) => () => void }
const GuardOf = createContext<Guard | null>(null);
/** Whether the window this is in is the last one opened: a window opened over it takes the keys. */
const LastOf = createContext<() => boolean>(() => true);

/** Marks the window this is in as holding changes that closing would lose (false once they are sent or saved). */
export function useDirty(dirty: boolean): void {
  const g = useContext(GuardOf);
  useEffect(() => { if (g) g.dirty.current = dirty; }, [g, dirty]);
  useEffect(() => () => { if (g) g.dirty.current = false; }, [g]);
}

/** close, asked first when the window's form holds changes. */
function useGuard(): Guard {
  const dirty = useRef(false), asked = useRef(false);
  return useMemo(() => ({
    dirty,
    guard: close => async () => {
      // one click can close twice (the ×: its own handler and the window's): asked once
      if (asked.current) return;
      if (dirty.current) {
        asked.current = true;
        try { if (!await ask({ title: 'Discard your changes?', message: 'The changes made in this window will be lost.', action: 'Discard', danger: true, cancel: 'Keep editing' })) return; }
        finally { asked.current = false; }
      }
      dirty.current = false;
      close();
    },
  }), []);
}

/** A button inside a window that closes it: asks first when changes would be lost, as the window's own × does. */
export function DismissButton({ onClose, children = 'Cancel' }: { onClose: () => void; children?: React.ReactNode }) {
  return <Button onClick={guarded(useContext(GuardOf), onClose)}>{children}</Button>;
}

const guarded = (g: Guard | null, close: () => void) => g ? g.guard(close) : close;

export function Dialog({ opened: asked, onClose, title, subtitle, size = 620, fullScreen, flush, closeOnEscape = true, onTop, children }: DialogProps) {
  // inside a HoldScope: hidden while its task is put aside, its content kept as it was (Held.tsx)
  const scope = useContext(HeldContext), opened = asked && !scope.held;
  const g = useGuard(), latest = useRef(onClose);
  latest.current = onClose;
  const tryClose = useMemo(() => g.guard(() => latest.current()), [g]);
  useOverlay(opened, onClose);  // Back is a deliberate step back: it closes the window as it is
  const above = useMemo(() => opened ? stack.length : 0, [opened]);  // the windows already open when this one opened
  const last = useEscape(opened, closeOnEscape, tryClose);
  const phone = usePhone();  // a phone: every window fills the screen
  fullScreen = fullScreen || phone;
  return <GuardOf.Provider value={g}><LastOf.Provider value={last}><Modal.Root opened={opened} onClose={tryClose} size={size} centered fullScreen={fullScreen} closeOnEscape={false} zIndex={(onTop ? ON_TOP_Z : BASE_Z) + above}
    keepMounted={!!scope.hold} keepMountedMode="display-none">  {/* (not React's Activity: a task put aside keeps running, its prompt still being written) */}
    <Modal.Overlay backgroundOpacity={0.55} blur={6} />
    <Modal.Content radius={fullScreen ? 0 : 'lg'}>
      {title != null ? <><DialogHeader title={title} subtitle={subtitle} onClose={onClose} />{flush ? children : <DialogBody>{children}</DialogBody>}</> : children}
    </Modal.Content>
  </Modal.Root></LastOf.Provider></GuardOf.Provider>;
}

export function DialogHeader({ title, subtitle, onClose }: { title: React.ReactNode; subtitle?: React.ReactNode; onClose: () => void }) {
  const close = guarded(useContext(GuardOf), onClose), { hold } = useContext(HeldContext);
  return <Modal.Header className={s.header}>
    <Modal.Title>{title}{subtitle && <Text span size="xs" c="dimmed" ml={10}>{subtitle}</Text>}</Modal.Title>
    {hold && <span className={s.hold}><IconButton icon="minus" label="Put aside" onClick={hold} /></span>}
    <Modal.CloseButton onClick={close} ml={hold ? 0 : undefined} />
  </Modal.Header>;
}

export function DialogBody({ children }: { children: React.ReactNode }) {
  return <Modal.Body pt="sm">{children}</Modal.Body>;
}

/** The bottom line of a queueing window. status: what Queue would do (or why it can't). */
/** why: what stops the queueing now (the button is disabled), said in red where the status goes. action: a button of
 * the window's own beside Close (Open in canvas), there whatever the status says. */
export function QueueFooter({ status, why, action, onClose, label, disabled, busy, onQueue, onEscape, minWidth }: {
  status: React.ReactNode; why?: string | null; action?: React.ReactNode; onClose: () => void; label: string; disabled?: boolean; busy?: boolean /* queueing now */; onQueue: (front: boolean) => void;
  onEscape?: () => void; minWidth?: number }) {
  const keys = useRef<(e: KeyboardEvent) => void>(() => {}), last = useContext(LastOf), close = guarded(useContext(GuardOf), onClose);
  const { held } = useContext(HeldContext);
  keys.current = e => {
    if (held) return;      // put aside (Held.tsx): the window is not there to take keys. Esc is the page's, Ctrl+Enter queues nothing
    if (asking()) return;  // a question over the window: its keys
    if (e.key === 'Escape' && !last()) return;  // a window opened over this one: its Esc
    if (recording.on) return;
    const front = pressed(e, 'window.queue_top');
    if (front || pressed(e, 'window.queue')) { e.preventDefault(); onQueue(front); }  // the window decides (it may queue once a model loads)
    else if (e.key === 'Escape' && onEscape && !listWasOpen) { e.preventDefault(); onEscape(); }
  };
  useEffect(() => {
    const h = (e: KeyboardEvent) => keys.current(e); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h);
  }, []);
  return <footer className={s.foot}>
    <div className={s.status} role={why ? 'alert' : undefined}>{why ? <span className="bad">{why}</span> : status}</div>
    {action}
    <Button onClick={close}>Close</Button>
    <QueueButton label={label} disabled={disabled || !!why} busy={busy} onQueue={onQueue} minWidth={minWidth} />
  </footer>;
}
