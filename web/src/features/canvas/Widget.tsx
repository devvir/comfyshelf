// One widget on a node: the field its input's type makes (number, text, list, switch), or a plain value
// (a node the engine doesn't know, a page-only node).
import type { ReactNode } from 'react';
import { Dropdown, IconButton, NumberField, showMenuAt, TextArea, TextField, Toggle } from '../../ui';
import s from './Canvas.module.css';
import { comboOptions, specOpts, specType, type Spec } from './doc';

export const CONTROL = ['fixed', 'increment', 'decrement', 'randomize'];
const FIELD = 'nodrag';  // a long text also keeps the wheel (it scrolls)

const decimals = (x: unknown) => { const s = String(x ?? ''); return s.includes('.') ? s.split('.')[1].length : 0; };

/** A field for an input of the engine's (its spec says which). */
export function SpecField({ name, spec, value, onChange }: { name: string; spec: Spec; value: unknown; onChange: (v: unknown) => void }) {
  const t = specType(spec), o = specOpts(spec);
  if (t === 'INT' || t === 'FLOAT') {
    const int = t === 'INT';
    return <NumberField className={FIELD} size="xs" kind={int ? 'int' : 'float'} aria-label={name} value={value as number}
      min={o.min} max={o.max} step={o.step ?? (int ? 1 : 0.01)} decimalScale={int ? 0 : Math.max(decimals(o.round ?? o.step ?? 0.01), 2)}
      onChange={v => onChange(typeof v === 'number' ? v : v === '' ? v : Number(v))} />;
  }
  if (t === 'BOOLEAN') return <Toggle label={String(value ? o.label_on ?? name : o.label_off ?? name)} checked={!!value} onChange={onChange} />;
  if (t === 'COMBO') {
    const data = comboOptions(spec).map(String);
    return <Dropdown className={FIELD} size="xs" aria-label={name} searchable={data.length > 8} data={data} value={value == null ? null : String(value)}
      onChange={v => onChange(comboOptions(spec).find(x => String(x) === v) ?? v)} />;
  }
  return <TextOf name={name} value={value} multiline={!!o.multiline} placeholder={o.placeholder} onChange={onChange} />;
}

export function TextOf({ name, value, multiline, placeholder, onChange }: { name: string; value: unknown; multiline?: boolean; placeholder?: string; onChange: (v: string) => void }) {
  return multiline
    ? <TextArea className={`${FIELD} nowheel`} size="xs" aria-label={name} autosize minRows={3} maxRows={14} placeholder={placeholder} value={String(value ?? '')} onChange={onChange} />
    : <TextField className={FIELD} size="xs" aria-label={name} placeholder={placeholder} value={String(value ?? '')} onChange={onChange} />;
}

/** A value with no spec: edited as what it is. */
export function PlainField({ name, value, onChange }: { name: string; value: unknown; onChange: (v: unknown) => void }) {
  if (typeof value === 'number') return <NumberField className={FIELD} size="xs" kind="float" decimalScale={6} aria-label={name} value={value}
    onChange={v => onChange(typeof v === 'number' ? v : Number(v) || 0)} />;
  if (typeof value === 'boolean') return <Toggle label={name} checked={value} onChange={onChange} />;
  if (typeof value === 'string') return <TextOf name={name} value={value} multiline={value.length > 40 || value.includes('\n')} onChange={onChange} />;
  return <code className="muted">{JSON.stringify(value)?.slice(0, 80)}</code>;
}

const CONTROL_ICON = { fixed: 'lock', increment: 'plus', decrement: 'minus', randomize: 'shuffle' } as const;

/** What a value (a seed) does after each run: a button beside its field, its menu the four ways. */
export function ControlButton({ value, onChange }: { value: unknown; onChange: (v: string) => void }) {
  const now = CONTROL.includes(String(value)) ? String(value) as keyof typeof CONTROL_ICON : 'fixed';
  return <IconButton className={FIELD} icon={CONTROL_ICON[now]} iconSize={14} size="md" tone="default" label={`After a run: ${now}`}
    onClick={e => showMenuAt(e.currentTarget, CONTROL.map(c => ({ label: c, on: c === now, run: () => onChange(c) })))} />;
}

/** A field with its control button on its right. */
export function Controlled({ children, value, onChange }: { children: ReactNode; value: unknown; onChange: (v: string) => void }) {
  return <span className={s.controlled}>{children}<ControlButton value={value} onChange={onChange} /></span>;
}
