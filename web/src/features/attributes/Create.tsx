// The attributes given when an image is made (shown at creation: Settings): New task's rows and the canvas output
// node's fields, each its type's field. Values travel with the job (app/attributes/creation.py).
import { useFacetValues } from '../../api/queries';
import type { Filters } from '../../store/ui';
import { FormRow } from '../../ui';
import { useAttributes, type Attribute } from './api';
import { EditorOf } from './ui';

export type Values = Record<string, unknown>;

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

/** New task: a row each. placeholder: what an attribute set on the prompt has when left empty. */
export function CreateRows({ values, onChange, inherit }: { values: Values; onChange: (v: Values) => void; inherit: string }) {
  return <>{useCreatable().map(a => <FormRow key={a.id} label={a.label}>
    <Field a={a} values={values} onChange={onChange} size="xs" placeholder={a.on_prompt ? inherit : 'none'} />
  </FormRow>)}</>;
}

/** The canvas's output node: a field each, named as the node's widgets are. */
export function CreateWidgets({ values, onChange, row }: { values: Values; onChange: (v: Values, changed: string) => void; row: string }) {
  return <>{useCreatable().map(a => <div key={a.id} className={row}><label>{a.label.toLowerCase()}</label>
    <Field a={a} values={values} onChange={v => onChange(v, a.id)} size="xs" className="nodrag" placeholder="none" />
  </div>)}</>;
}
