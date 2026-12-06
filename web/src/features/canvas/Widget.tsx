// One widget on a node: the field its input's type makes (number, text, list, switch), or a plain value
// (a node the engine doesn't know, a page-only node).
import { memo, useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { Dropdown, IconButton, ScrubNumber, showMenuAt, TextArea, TextField, Toggle } from '../../ui';
import s from './Canvas.module.css';
import { comboOptions, specOpts, specType, type Spec } from './doc';
import { weigh } from './attention';

export const CONTROL = ['fixed', 'increment', 'decrement', 'randomize'];
const FIELD = 'nodrag';  // a long text also keeps the wheel (it scrolls)


/** A number on a node, as ComfyUI's: − value +, dragged or typed (ScrubNumber). */
function NumberOf({ name, value, int, min, max, step = 1, onChange }: { name: string; value: unknown; int?: boolean; min?: number; max?: number; step?: number;
  onChange: (v: number) => void }) {
  return <ScrubNumber className={FIELD} label={name} value={Number(value) || 0} int={int} min={min} max={max} step={step} onChange={onChange} />;
}

/** A field for an input of the engine's (its spec says which). */
export function SpecField({ name, spec, value, onChange }: { name: string; spec: Spec; value: unknown; onChange: (v: unknown) => void }) {
  const t = specType(spec), o = specOpts(spec);
  if (t === 'INT' || t === 'FLOAT') {
    const int = t === 'INT';
    return <NumberOf name={name} value={value} int={int} min={o.min} max={o.max} step={o.step ?? (int ? 1 : 0.01)} onChange={onChange} />;
  }
  if (t === 'BOOLEAN') return <Toggle label={String(value ? o.label_on ?? name : o.label_off ?? name)} checked={!!value} onChange={onChange} />;
  if (t === 'COMBO') {
    const data = comboOptions(spec).map(String);
    return <Dropdown className={FIELD} size="xs" aria-label={name} searchable={data.length > 8} data={data} value={value == null ? null : String(value)}
      onChange={v => onChange(comboOptions(spec).find(x => String(x) === v) ?? v)} />;
  }
  return <TextOf name={name} value={value} multiline={!!o.multiline} placeholder={o.placeholder} onChange={onChange} />;
}

/** Text on a node: a plain field the browser owns while you type (its own undo, selection, cursor). The node is
 * told each change; a change from elsewhere (undo on the canvas, a new value) is shown when the field is not in use.
 * The field has no starting text through React (React rewrites a text area's starting text after every key,
 * and the browser then undoes key by key instead of word by word): it is set once, directly. */
export function TextOf({ name, value, multiline, placeholder, onChange }: { name: string; value: unknown; multiline?: boolean; placeholder?: string; onChange: (v: string) => void }) {
  const ref = useRef<HTMLInputElement & HTMLTextAreaElement>(null), text = String(value ?? '');
  const tell = useRef(onChange);
  tell.current = onChange;
  const send = useCallback((v: string) => tell.current(v), []);
  useEffect(() => { const el = ref.current; if (el && document.activeElement !== el && el.value !== text) el.value = text; }, [text]);
  const [first] = useState(text);
  useLayoutEffect(() => { if (ref.current) ref.current.value = first; }, [first]);  // set here, not as defaultValue: React rewrites that after every key
  return <Field fieldRef={ref} name={name} multiline={!!multiline} placeholder={placeholder} onChange={send} />;
}

const Field = memo(function Field({ fieldRef, name, multiline, placeholder, onChange }: {
  fieldRef: React.RefObject<HTMLInputElement & HTMLTextAreaElement | null>; name: string; multiline: boolean; placeholder?: string; onChange: (v: string) => void }) {
  return multiline
    ? <TextArea ref={fieldRef} className={`${FIELD} nowheel`} size="xs" aria-label={name} autosize minRows={3} maxRows={14} placeholder={placeholder}
        onChange={onChange}
        onKeyDown={e => {  // Ctrl+Up / Ctrl+Down: the selection (or the word at the cursor) weighs more or less, as one step to undo
          if (!(e.ctrlKey || e.metaKey) || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
          e.preventDefault();
          const el = e.currentTarget, w = weigh(el.value, el.selectionStart, el.selectionEnd, e.key === 'ArrowUp');
          if (w.text === el.value) return;
          let from = 0; while (from < el.value.length && el.value[from] === w.text[from]) from++;
          let end = 0; while (end < el.value.length - from && el.value[el.value.length - 1 - end] === w.text[w.text.length - 1 - end]) end++;
          el.setSelectionRange(from, el.value.length - end);
          document.execCommand('insertText', false, w.text.slice(from, w.text.length - end));  // as typed: the field's own undo takes it
          el.setSelectionRange(w.start, w.end);
        }} />
    : <TextField ref={fieldRef} className={FIELD} size="xs" aria-label={name} placeholder={placeholder} onChange={onChange} />;
});

/** A value with no spec: edited as what it is. */
export function PlainField({ name, value, onChange }: { name: string; value: unknown; onChange: (v: unknown) => void }) {
  if (typeof value === 'number') return <NumberOf name={name} value={value} onChange={onChange} />;
  if (typeof value === 'boolean') return <Toggle label={name} checked={value} onChange={onChange} />;
  if (typeof value === 'string') return <TextOf name={name} value={value} multiline={value.length > 40 || value.includes('\n')} onChange={onChange} />;
  return <code className="muted">{JSON.stringify(value)?.slice(0, 80)}</code>;
}

const CONTROL_ICON = { fixed: 'lock', increment: 'plus', decrement: 'minus', randomize: 'shuffle' } as const;

/** What a value (a seed) does after each run: a button beside its field, its menu the four ways. */
export function ControlButton({ value, onChange }: { value: unknown; onChange: (v: string) => void }) {
  const now = CONTROL.includes(String(value)) ? String(value) as keyof typeof CONTROL_ICON : 'fixed';
  return <IconButton className={FIELD} icon={CONTROL_ICON[now]} iconSize={14} size="md" tone="default" label={`Control: ${now}`}
    onClick={e => showMenuAt(e.currentTarget, CONTROL.map(c => ({ label: c, on: c === now, run: () => onChange(c) })))} />;
}

/** A field with its control button on its right. */
export function Controlled({ children, value, onChange }: { children: ReactNode; value: unknown; onChange: (v: string) => void }) {
  return <span className={s.controlled}>{children}<ControlButton value={value} onChange={onChange} /></span>;
}
