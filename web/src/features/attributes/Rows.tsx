// An image's attributes in the side panel: one row each (those shown there, Settings), its value a link that opens
// its window. Those set on the prompt go with the prompt; the others in a part of their own.
import type { Card } from '../../api/types';
import { session } from '../../store/session';
import { Clickable, KeyValues } from '../../ui';
import { useAttributes } from './api';
import { textOf } from './ui';

export function AttributeRows({ d, onPrompt }: { d: Card; onPrompt: boolean }) {
  const all = useAttributes() ?? [];
  const shown = all.filter(a => a.settable && a.show.panel && a.on_prompt === onPrompt && d.attrs?.[a.id]);
  if (!shown.length) return null;
  return <KeyValues rows={shown.map(a => {
    const v = d.attrs![a.id];
    return [a.label.toLowerCase(), <Clickable key={a.id} link onClick={() => session().set({ edit: { attr: a.id, images: [d] } })}
      title={a.on_prompt ? (v.own ? 'Its own' : "Its prompt's") : undefined}>{textOf(a, v.value)}{v.own ? ' *' : ''}</Clickable>];
  })} />;
}
