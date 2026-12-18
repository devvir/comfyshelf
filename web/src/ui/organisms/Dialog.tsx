// A window over the page. With a title, it lays out its own header and body; without one, its content does
// (DialogHeader, DialogBody), for a window whose title comes from what it loads. QueueFooter: the status, Close
// and Queue (Ctrl+Enter queues at the end, Shift+Enter at the top; Esc: onEscape, unless a list is open).
import { useEffect, useMemo, useRef } from 'react';
import { Modal, Text } from '@mantine/core';
import { Button } from '../atoms';
import { QueueButton } from '../molecules';
import { asking, useOverlay } from './overlay';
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
const listOpen = () => [...document.querySelectorAll('.mantine-Popover-dropdown')].some(x => x.checkVisibility());

function useEscape(opened: boolean, enabled: boolean, onClose: () => void) {
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!opened) return;
    const me = Symbol('window');
    stack.push(me);
    const key = (e: KeyboardEvent) => {
      if (e.key !== 'Escape' || stack[stack.length - 1] !== me || !enabled || listOpen()) return;  // a question asked from a window is the last one opened
      e.preventDefault();
      close.current();
    };
    window.addEventListener('keydown', key);
    return () => { window.removeEventListener('keydown', key); stack.splice(stack.indexOf(me), 1); };
  }, [opened, enabled]);
}

export function Dialog({ opened, onClose, title, subtitle, size = 620, fullScreen, flush, closeOnEscape = true, onTop, children }: DialogProps) {
  useOverlay(opened, onClose);
  const above = useMemo(() => opened ? stack.length : 0, [opened]);  // the windows already open when this one opened
  useEscape(opened, closeOnEscape, onClose);
  const phone = usePhone();  // a phone: every window fills the screen
  fullScreen = fullScreen || phone;
  return <Modal.Root opened={opened} onClose={onClose} size={size} centered fullScreen={fullScreen} closeOnEscape={false} zIndex={(onTop ? ON_TOP_Z : BASE_Z) + above}>
    <Modal.Overlay backgroundOpacity={0.55} blur={6} />
    <Modal.Content radius={fullScreen ? 0 : 'lg'}>
      {title != null ? <><DialogHeader title={title} subtitle={subtitle} onClose={onClose} />{flush ? children : <DialogBody>{children}</DialogBody>}</> : children}
    </Modal.Content>
  </Modal.Root>;
}

export function DialogHeader({ title, subtitle, onClose }: { title: React.ReactNode; subtitle?: React.ReactNode; onClose: () => void }) {
  return <Modal.Header className={s.header}>
    <Modal.Title>{title}{subtitle && <Text span size="xs" c="dimmed" ml={10}>{subtitle}</Text>}</Modal.Title>
    <Modal.CloseButton onClick={onClose} />
  </Modal.Header>;
}

export function DialogBody({ children }: { children: React.ReactNode }) {
  return <Modal.Body pt="sm">{children}</Modal.Body>;
}

/** The bottom line of a queueing window. status: what Queue would do (or why it can't). */
export function QueueFooter({ status, onClose, label, disabled, busy, onQueue, onEscape, minWidth }: {
  status: React.ReactNode; onClose: () => void; label: string; disabled?: boolean; busy?: boolean /* queueing now */; onQueue: (front: boolean) => void;
  onEscape?: () => void; minWidth?: number }) {
  const keys = useRef<(e: KeyboardEvent) => void>(() => {}), mine = useRef(0);
  keys.current = e => {
    if (asking()) return;  // a question over the window: its keys
    if (e.key === 'Escape' && stack.length > mine.current) return;  // a window opened over this one: its Esc
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); onQueue(e.shiftKey); }  // the window decides (it may queue once a model loads)
    else if (e.key === 'Escape' && onEscape && ![...document.querySelectorAll('.mantine-Popover-dropdown')].some(x => x.checkVisibility())) { e.preventDefault(); onEscape(); }
  };
  useEffect(() => {
    mine.current = stack.length;  // the windows open with this one, this one last
    const h = (e: KeyboardEvent) => keys.current(e); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h);
  }, []);
  return <footer className={s.foot}>
    <div className={s.status}>{status}</div>
    <Button onClick={onClose}>Close</Button>
    <QueueButton label={label} disabled={disabled} busy={busy} onQueue={onQueue} minWidth={minWidth} />
  </footer>;
}
