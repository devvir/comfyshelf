// A task setting's field, for every window that queues work (New task, Enhance, a template's window): one field per
// kind of value, so a new window composes these instead of drawing its own. Varies: what a batch shows where the
// chosen items hold different values.
import { Dropdown, NumberField, TextArea, TextField, Toggle } from '../atoms';
import { FormRow } from './Form';
import { ComfySelect } from './Pickers';

export const VARIES = 'Varies', VARIES_TIP = 'Values differ';

/** A number or a choice, as a model's settings are (steps, cfg, a sampler). */
export type Setting = { key: string; label: string; type: string; options?: string[] | null };

/** A setting in its row. A batch: what all have (all), or Varies; a change sets it for all. mixed: the places it is
 * written to hold different values. */
export function SettingField({ x, value, batch = false, set = true, all, mixed, onChange }: { x: Setting; value: any; batch?: boolean; set?: boolean;
  all?: any; mixed?: boolean; onChange: (v: any) => void }) {
  const varies = mixed || (batch && !set && all == null), shown = varies ? null : batch && !set ? all : value;
  return <FormRow label={x.label}><div title={varies ? VARIES_TIP : undefined}>
    {x.type === 'select'
      ? <Dropdown searchable value={shown ?? null} placeholder={varies ? VARIES : undefined} data={x.options || []} onChange={onChange} aria-label={x.label} />
      : <NumberField kind={x.type === 'int' ? 'int' : 'float'} value={shown ?? ''} placeholder={varies ? VARIES : undefined} min={0} aria-label={x.label}
          onChange={v => onChange(v === '' ? '' : Number(v))} />}
  </div></FormRow>;
}

/** An input as ComfyUI declares it: INT, FLOAT, BOOLEAN, COMBO, or text (multiline: a box). */
export type Input = { name: string; kind: string; options?: unknown[] | null; multiline?: boolean | null; labels?: Record<string, string> | null;
  min?: number | null; max?: number | null; step?: number | null };

/** An input's field, as its widget in the workflow is. Empty is undefined: the workflow's own value. */
export function ValueField({ s, value, onChange }: { s: Input; value: unknown; onChange: (v: unknown) => void }) {
  if (s.kind === 'INT' || s.kind === 'FLOAT')
    return <NumberField kind={s.kind === 'INT' ? 'int' : 'float'} min={s.min ?? undefined} max={s.max ?? undefined} step={s.step ?? undefined}
      value={value as number ?? ''} onChange={v => onChange(v === '' ? undefined : v)} aria-label={s.name} />;
  if (s.kind === 'BOOLEAN') return <Toggle checked={!!value} label={s.name} onChange={onChange} />;
  if (s.kind === 'COMBO') return <ComfySelect value={value == null ? null : String(value)} data={(s.options ?? []).map(String).map(o => s.labels?.[o] ? { value: o, label: s.labels[o] } : o)} onChange={onChange} aria-label={s.name} />;  // a file with a name of the user's: by that name
  if (s.multiline) return <TextArea value={String(value ?? '')} minRows={3} maxRows={10} onChange={onChange} aria-label={s.name} />;
  return <TextField value={String(value ?? '')} onChange={onChange} aria-label={s.name} />;
}

/** An enhancement's choice: the file it started from also stays in the gallery (it is the result's artifact either way). */
/** label and tip: what is kept, where it is not the file the task starts from (a try made again: the try). */
export function KeepOriginal({ value, onChange, label = 'Keep the original', tip }: { value: boolean; onChange: (v: boolean) => void; label?: string; tip?: string }) {
  return <FormRow label={label} tip={tip}><Toggle checked={value} label={label} onChange={onChange} /></FormRow>;
}
