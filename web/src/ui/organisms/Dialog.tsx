// A window over the page. With a title, it lays out its own header and body; without one, its content does
// (DialogHeader, DialogBody), for a window whose title comes from what it loads. QueueFooter: the status, Close
// and Queue (Ctrl+Enter queues at the end, Shift+Enter at the top; Esc: onEscape, unless a list is open).
import { useEffect, useRef } from 'react';
import { Modal, Text } from '@mantine/core';
import { Button } from '../atoms';
import { QueueButton } from '../molecules';
import { asking } from './Confirm';
import { useOverlay } from './overlay';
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

export function Dialog({ opened, onClose, title, subtitle, size = 620, fullScreen, flush, closeOnEscape = true, onTop, children }: DialogProps) {
  useOverlay(opened);
  const phone = usePhone();  // a phone: every window fills the screen
  fullScreen = fullScreen || phone;
  return <Modal.Root opened={opened} onClose={onClose} size={size} centered fullScreen={fullScreen} closeOnEscape={closeOnEscape} zIndex={onTop ? 400 : undefined}>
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
export function QueueFooter({ status, onClose, label, disabled, onQueue, onEscape, minWidth }: {
  status: React.ReactNode; onClose: () => void; label: string; disabled?: boolean; onQueue: (front: boolean) => void;
  onEscape?: () => void; minWidth?: number }) {
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = e => {
    if (asking()) return;  // a question over the window: its keys
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); onQueue(e.shiftKey); }  // the window decides (it may queue once a model loads)
    else if (e.key === 'Escape' && onEscape && ![...document.querySelectorAll('.mantine-Popover-dropdown')].some(x => x.checkVisibility())) { e.preventDefault(); onEscape(); }
  };
  useEffect(() => { const h = (e: KeyboardEvent) => keys.current(e); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h); }, []);
  return <footer className={s.foot}>
    <div className={s.status}>{status}</div>
    <Button onClick={onClose}>Close</Button>
    <QueueButton label={label} disabled={disabled} onQueue={onQueue} minWidth={minWidth} />
  </footer>;
}
