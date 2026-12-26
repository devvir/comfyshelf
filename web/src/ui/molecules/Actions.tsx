// Small groups of controls with one job each: QueueButton (and its neighbour: at the top), AutoButton (back to the app's
// own value), Pager (‹ where you are ›), ToolbarField (a label and its control in a toolbar), InlineEdit
// (text saved when you leave it), DownloadLink, MissingNotice (what ComfyUI needs, with links), KeyValues.
import { useEffect, useRef, useState } from 'react';
import { Group, List, Text } from '@mantine/core';
import { Button, Code, GhostButton, Icon, IconButton, Link, Notice, Suggest, TextField, Tip } from '../atoms';
import { useKeysOf } from '../../lib/shortcuts';
import { toastError } from '../notify';
import s from './Actions.module.css';

const QUEUE = { end: 'window.queue', top: 'window.queue_top' };
/** The window's main button: queues at the end. The button beside it queues at the top (so does Shift+click).
 *  busy: the request is on its way. The button shows it is working (a spinner), which is not how it looks with
 *  nothing to do (disabled). A second press meanwhile does nothing. */
export function QueueButton({ label, disabled, busy, onQueue, minWidth = 110, commands = QUEUE }: { label: string; disabled?: boolean; busy?: boolean; onQueue: (front: boolean) => void; minWidth?: number;
  commands?: { end: string; top: string } /* whose keys it shows: a window's, or the canvas's */ }) {
  const keysOf = useKeysOf(), front = keysOf(commands.top);
  return <Group gap={2} wrap="nowrap">
    <Tip label={keysOf(commands.end) ?? 'Queue at the end'}>
      <Button tone="primary" miw={minWidth} data-autofocus disabled={disabled && !busy} loading={busy} aria-busy={busy || undefined} className={s.queue} onClick={e => onQueue(e.shiftKey)}>{label}</Button>
    </Tip>
    <Tip label={`Queue at the top${front ? ` (${front})` : ''}`}>
      <Button tone="primary" px={9} aria-label="Queue at the top" disabled={disabled || busy} className={s.front} onClick={() => onQueue(true)}><Icon name="top" size={18} /></Button>
    </Tip>
  </Group>;
}

/** Puts a setting back to the app's own value; hidden (keeping its place) while it is. */
export function AutoButton({ active, title, onClick, disabled }: { active: boolean; title: string; onClick: () => void; disabled?: boolean }) {
  return <GhostButton title={title} disabled={disabled} style={{ visibility: active ? undefined : 'hidden' }} onClick={onClick}>Auto</GhostButton>;
}

/** ‹ label ›: previous and next (pages, prompts). */
export function Pager({ label, onPrev, onNext, canPrev, canNext, what = 'page', size = 30, commands }: {
  label: React.ReactNode; onPrev: () => void; onNext: () => void; canPrev: boolean; canNext: boolean; what?: string; size?: number; commands?: [previous: string, next: string] }) {
  return <Group gap={6} c="dimmed" wrap="nowrap">
    <IconButton icon="prev" tone="default" size={size} label={`Previous ${what}`} command={commands?.[0]} tip={commands ? undefined : false} disabled={!canPrev} onClick={onPrev} />
    {label}
    <IconButton icon="next" tone="default" size={size} label={`Next ${what}`} command={commands?.[1]} tip={commands ? undefined : false} disabled={!canNext} onClick={onNext} />
  </Group>;
}

/** "Sort [newest]": a toolbar's label and its control. */
export function ToolbarField({ label, title, children }: { label: string; title?: string; children: React.ReactNode }) {
  // a label: the field is named by it (screen readers, and tests that find it by its name)
  return <Group component="label" gap={6} wrap="nowrap" title={title}><Text size="sm" c="dimmed">{label}</Text>{children}</Group>;
}

/** Text saved when you leave the field or press Enter, if it changed; outlined once saved. suggestions:
 * offered as you type (any text is fine). */
export function InlineEdit({ value, save, placeholder, label, named, suggestions, maxLength, w }: {
  value: string; save: (v: string) => Promise<unknown>; placeholder?: string; label?: string; named?: string /* its name where a label beside it already says it */; suggestions?: string[]; maxLength?: number; w?: number }) {
  const [v, setV] = useState(value), [saved, setSaved] = useState(false);
  const sent = useRef<string | null>(null);  // Enter saves, then leaving the field doesn't save it again
  useEffect(() => { setV(value); setSaved(false); sent.current = null; }, [value]);
  const commit = (text = v) => {
    const x = text.trim(); if (x === value || x === sent.current) return;
    sent.current = x; save(x).then(() => setSaved(true), e => { sent.current = null; setV(value); toastError(e); });  // refused: as it was, with the reason
  };
  const p = { size: 'xs' as const, value: v, label, 'aria-label': named, placeholder, maxLength, w, title: v, classNames: { input: saved ? s.saved : undefined } };
  const blurOnEnter = (e: React.KeyboardEvent) => { if (e.key === 'Enter' && !e.defaultPrevented) (e.currentTarget as HTMLInputElement).blur(); };
  return suggestions
    ? <Suggest {...p} data={suggestions} onChange={x => { setV(x); setSaved(false); }} onBlur={() => commit()} onCommit={commit} />
    : <TextField {...p} onChange={x => { setV(x); setSaved(false); }} onBlur={() => commit()} onKeyDown={blurOnEnter} />;
}

/** A title as text that a double click turns into a field to rename it, as ComfyUI's canvas does: Enter or leaving
 *  the field renames, Escape leaves it as it was; an unchanged name changes nothing, nor does an empty one. The keys
 *  typed stay in the field (the canvas around it does not see them). unnamed: what is shown while there is no name; the
 *  name can then be emptied, which takes it away. button: an edit button beside it, which says this. */
export function TitleEdit({ value, rename, label, className, fieldClassName, title, unnamed, button, maxLength, ...rest }: {
  value: string; rename: (v: string) => void; label: string; className?: string; fieldClassName?: string; title?: string; unnamed?: React.ReactNode; button?: string; maxLength?: number;
  [data: `data-${string}`]: unknown }) {
  const [naming, setNaming] = useState(false);
  const done = (t: string) => { setNaming(false); const v = t.trim(); if ((v || unnamed != null) && v !== value) rename(v); };
  return naming
    ? <input className={fieldClassName ?? s.naming} aria-label={label} defaultValue={value} maxLength={maxLength} autoFocus onFocus={e => e.currentTarget.select()}
        onBlur={e => done(e.currentTarget.value)}
        onKeyDown={e => { e.stopPropagation(); if (e.key === 'Enter') done(e.currentTarget.value); if (e.key === 'Escape') setNaming(false); }} />
    : <><span className={className} title={title} {...rest} onDoubleClick={() => setNaming(true)}>{value || unnamed}</span>
      {button && <IconButton icon="edit" iconSize={14} size={22} label={button} onClick={() => setNaming(true)} />}</>;
}

/** A download link; when its file name says nothing (diffusion_pytorch_model.safetensors), what to save it as, and where. */
export function DownloadLink({ url, file, folder, label = 'download' }: { url: string | null; file?: string; folder?: string | null; label?: string }) {
  if (!url) return null;
  const path = url.split('?')[0];
  return <><Link href={url}>{label}</Link>{file && path.endsWith('.safetensors') && !path.endsWith('/' + file) && <> as <Code>{file}</Code></>}
    {folder && <> to {folder}</>}</>;
}

export interface Needed { name: string; url: string; where: string; optional?: string | null; size?: string }
/** What ComfyUI lacks, each with where to get it and where it goes. blocking: can't go on without them. action: a
 * control beside each (Download, Install); all: one for every item at once; note: a line under the list. */
export function MissingNotice({ items, blocking, action, all, note }: {
  items: Needed[]; blocking: boolean; action?: (n: Needed) => React.ReactNode; all?: React.ReactNode; note?: React.ReactNode }) {
  return <Notice tone={blocking ? 'error' : 'warn'} title={blocking ? 'Missing files' : 'Optional files'}>
    <List size="sm" spacing={6}>{items.map(m => <List.Item key={m.name}>
      <Group gap={8} wrap="wrap" justify="space-between">
        {/* a file name has no spaces: it breaks anywhere rather than push the button out; with no room beside it, the button goes under */}
        <span style={{ flex: '1 1 14rem', minWidth: 0, overflowWrap: 'anywhere' }}><Link href={m.url}>{m.name}</Link> → {m.where}{m.optional ? ` (${m.optional})` : ''}{m.size ? ` · ${m.size}` : ''}</span>
        {action && <div style={{ flexShrink: 0, marginLeft: 'auto' }}>{action(m)}</div>}
      </Group>
    </List.Item>)}</List>
    {all && <Group mt={8}>{all}</Group>}
    {note && <Text size="xs" c="dimmed" mt={4}>{note}</Text>}
  </Notice>;
}

export type KeyValue = [string, React.ReactNode, string?];  // key, value, tooltip
/** Settings and facts as two columns (key, value). compact: one line each, cut short (an overlay on an image). */
export function KeyValues({ rows, compact }: { rows: KeyValue[]; compact?: boolean }) {
  return <dl className={s.kv} data-compact={compact || undefined}>{rows.map(([k, v, tip]) =>
    <div key={k} style={{ display: 'contents' }}><dt>{k}</dt><dd title={tip || undefined}>{v}</dd></div>)}</dl>;
}
