// An image's attributes in the side panel: one row each (those shown there, Settings), its value a link that opens
// its window. Those set on the prompt go with the prompt; the others in a part of their own.
import type { Card } from '../../api/types';
import { session } from '../../store/session';
import { Clickable, IconButton, KeyValues, Tag } from '../../ui';
import { addToFilters } from '../gallery/actions';
import { useAttributes, type Attribute } from './api';
import { textOf } from './ui';

/** Beside a value with a gallery filter (collection, tags...): its values added to what the filters pick. */
function ToFilters({ a, value }: { a: Attribute; value: unknown }) {
  const vals = (Array.isArray(value) ? value : [value]).filter(v => v != null && v !== '').map(String);
  if (!a.filter || a.show.sidebar == null || !vals.length) return null;
  return <IconButton icon="filter" iconSize={13} size={20} label="Add to filters"
    onClick={() => addToFilters(a.key, a.label, vals)} />;
}

export function AttributeRows({ d, onPrompt }: { d: Card; onPrompt: boolean }) {
  const all = useAttributes() ?? [];
  const shown = all.filter(a => a.settable && a.show.panel && a.on_prompt === onPrompt && d.attrs?.[a.id]);
  if (!shown.length) return null;
  return <KeyValues rows={shown.map(a => {
    const v = d.attrs![a.id];
    const over = a.on_prompt && v.own;
    return [a.label.toLowerCase(), <span key={a.id}><Clickable link onClick={() => session().set({ edit: { attr: a.id, images: [d] } })}
      title={over ? "Image override" : undefined}>{textOf(a, v.value)}</Clickable>{over && <> <Tag tone="warn" title="Image override">Override</Tag></>}
      <ToFilters a={a} value={v.value} /></span>];
  })} />;
}
