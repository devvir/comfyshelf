// The attributes given when an image is made (shown at creation: Settings): New task's rows and the canvas output
// node's fields, each its type's field. They are the prompt's (app/attributes/creation.py).
import { useFacetValues } from '../../api/queries';
import type { Filters } from '../../store/ui';
import { FormRow } from '../../ui';
import { useAttributes, type Attribute } from './api';
import { EditorOf } from './ui';
import s from './Create.module.css';

export type Values = Record<string, unknown>;

export const VARIES = 'Varies', VARIES_TIP = 'Values differ';

export const useCreatable = () => (useAttributes() ?? []).filter(a => a.settable && a.show.create);

/** What the gallery's filters pick, as values to start from (one collection, some tags...): only attributes New task
 *  shows, so nothing is given that the form does not show. */
export function fromFilters(all: Attribute[], f: Filters): Values {
  const out: Values = {};
  for (const a of all) {
    const v = f[a.key];
    if (a.settable && a.show.create && v?.length) out[a.id] = a.many ? v : v[0];
  }
  return out;
}

const NO_VALUES = (a: Attribute) => (a.many ? [] : '');

function Field({ a, values, onChange, placeholder, size, className }: { a: Attribute; values: Values; onChange: (v: Values) => void;
  placeholder?: string; size?: 'xs'; className?: string }) {
  const { data } = useFacetValues(a.key, '', false);
  return <EditorOf a={a} value={values[a.id] ?? NO_VALUES(a)} onChange={v => onChange({ ...values, [a.id]: v })} size={size} className={className}
    placeholder={placeholder} known={(data?.items ?? []).map(o => String(o.value))} />;
}

const empty = (v: unknown) => v == null || v === '' || (Array.isArray(v) && !v.length);

/** New task: a row each. shown: what the new images take from their source (a batch: what all have); varies: the
 *  ones where a batch's sources differ (each keeps its own, unless one is given for all). changed: what is given.
 *  locked: the prompt is the source's, and these are that prompt's: shown, not changed here (changing them would
 *  change every image of the prompt). An edited prompt unlocks them. */
export function CreateRows({ shown, varies, changed, onChange, locked }: { shown: Values; varies: string[]; changed: Values;
  onChange: (v: Values) => void; locked?: boolean }) {
  return <fieldset className={s.rows} disabled={locked} title={locked ? "The prompt's" : undefined}>{useCreatable().map(a => {
    const mixed = varies.includes(a.id) && !(a.id in changed);
    const values = { [a.id]: a.id in changed ? changed[a.id] : mixed ? NO_VALUES(a) : shown[a.id] };
    return <FormRow key={a.id} label={a.label}><div title={mixed ? VARIES_TIP : undefined}>
      <Field a={a} values={values} size="xs" placeholder={mixed ? VARIES : 'none'} onChange={v => {
        const next = { ...changed, [a.id]: v[a.id] };
        if (varies.includes(a.id) && empty(v[a.id])) delete next[a.id];  // emptied: each keeps its own again
        onChange(next);
      }} />
    </div></FormRow>;
  })}</fieldset>;
}

/** The canvas's output node: a field each, named as the node's widgets are. */
export function CreateWidgets({ values, onChange, row }: { values: Values; onChange: (v: Values, changed: string) => void; row: string }) {
  return <>{useCreatable().map(a => <div key={a.id} className={row}><label>{a.label.toLowerCase()}</label>
    <Field a={a} values={values} onChange={v => onChange(v, a.id)} size="xs" className="nodrag" placeholder="none" />
  </div>)}</>;
}
