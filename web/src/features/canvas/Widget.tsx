// One widget on a node: the field its input's type makes (number, text, list, switch), or a plain value
// (a node the engine doesn't know, a page-only node).
import { type ReactNode } from 'react';
import { IconButton, NodeField, showMenuAt, type Input } from '../../ui';
import s from './Canvas.module.css';
import { comboOptions, specOpts, specType, type Spec } from './doc';

export const CONTROL = ['fixed', 'increment', 'decrement', 'randomize'];
const FIELD = 'nodrag';  // a long text also keeps the wheel (it scrolls)

/** An input of the engine's (its spec), as the fields take it. */
export function inputOf(name: string, spec: Spec): Input {
  const o = specOpts(spec);
  return { name, kind: specType(spec), options: comboOptions(spec), multiline: o.multiline, min: o.min, max: o.max, step: o.step, on: o.label_on, off: o.label_off, placeholder: o.placeholder };
}

/** A field for an input of the engine's (its spec says which). */
export function SpecField({ name, spec, value, onChange }: { name: string; spec: Spec; value: unknown; onChange: (v: unknown) => void }) {
  return <NodeField className={FIELD} s={inputOf(name, spec)} value={value} onChange={onChange} />;
}

/** A value with no spec: edited as what it is. */
export function PlainField({ name, value, onChange }: { name: string; value: unknown; onChange: (v: unknown) => void }) {
  const kind = { number: 'FLOAT', boolean: 'BOOLEAN', string: 'STRING' }[typeof value as string];
  if (!kind) return <code className="muted">{JSON.stringify(value)?.slice(0, 80)}</code>;
  const long = typeof value === 'string' && (value.length > 40 || value.includes('\n'));
  return <NodeField className={FIELD} s={{ name, kind, multiline: long, step: 1 }} value={value} onChange={onChange} />;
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
