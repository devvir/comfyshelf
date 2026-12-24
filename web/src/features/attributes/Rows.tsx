// An image's attributes in the side panel: one row each (those shown there, Settings), its value a link that opens
// its window. Those set on the prompt come first, then the image's own. A value the image has over its prompt's is
// marked, and the mark says what the prompt has.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import type { Card } from '../../api/types';
import { session } from '../../store/session';
import { Clickable, IconButton, KeyValues } from '../../ui';
import { addToFilters } from '../gallery/actions';
import { useAttributes, type Attribute } from './api';
import { textOf } from './ui';
import { useLookOnly } from '../access/AccessGate';

/** Beside a value with a gallery filter (collection, tags...): its values added to what the filters pick. */
function ToFilters({ a, value }: { a: Attribute; value: unknown }) {
  const vals = (Array.isArray(value) ? value : [value]).filter(v => v != null && v !== '').map(String);
  if (!a.filter || a.show.sidebar == null || !vals.length) return null;
  return <IconButton icon="filter" iconSize={13} size={20} label="Add to filters"
    onClick={() => addToFilters(a.key, a.label, vals)} />;
}

const rowsOf = (all: Attribute[], d: Card, onPrompt: boolean) => all.filter(a => a.settable && a.show.panel && a.on_prompt === onPrompt && d.attrs?.[a.id]);
/** The image has attributes shown in the side panel. */
export const hasRows = (all: Attribute[], d: Card) => all.some(a => a.settable && a.show.panel && d.attrs?.[a.id]);

/** The values an image's prompt has, read when the image overrides one of them: what the override is over. */
function usePromptValues(hash: string | null | undefined, wanted: boolean) {
  return useQuery({ queryKey: ['shared-attrs', [hash]], enabled: wanted && !!hash, staleTime: 0, retry: false,
    queryFn: () => ok(client.POST('/api/attributes/prompts/values', { body: { ids: [hash!] } })) }).data?.attrs as Record<string, { value?: unknown }> | undefined;
}

export function AttributeRows({ d, onPrompt }: { d: Card; onPrompt: boolean }) {
  const all = useAttributes() ?? [], look = useLookOnly();  // a space only looked at: the values are read, not edited
  const shown = rowsOf(all, d, onPrompt);
  const under = usePromptValues(d.prompt_hash, shown.some(a => a.on_prompt && d.attrs![a.id].own));
  if (!shown.length) return null;
  const edit = (a: Attribute) => session().set({ edit: { attr: a.id, images: [d] } });
  return <KeyValues rows={shown.map(a => {
    const v = d.attrs![a.id];
    const over = a.on_prompt && v.own;
    return [a.label.toLowerCase(), <span key={a.id}>{look ? textOf(a, v.value, d) : <Clickable link onClick={() => edit(a)}>{textOf(a, v.value, d)}</Clickable>}
      {over && !look && <IconButton icon="override" iconSize={13} size={20} label="Override" data-override
        tip={under ? `Overrides prompt: ${textOf(a, under[a.id]?.value ?? a.options.default)}` : 'Override'} onClick={() => edit(a)} />}
      <ToFilters a={a} value={v.value} /></span>];
  })} />;
}
