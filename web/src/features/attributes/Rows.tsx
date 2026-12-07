// An image's attributes in the side panel: one row each (those shown there, Settings), its value a link that opens
// its window. Those set on the prompt go with the prompt; the others in a part of their own.
import type { Card } from '../../api/types';
import { session } from '../../store/session';
import { Clickable, KeyValues, Tag } from '../../ui';
import { useAttributes } from './api';
import { textOf } from './ui';

export function AttributeRows({ d, onPrompt }: { d: Card; onPrompt: boolean }) {
  const all = useAttributes() ?? [];
  const shown = all.filter(a => a.settable && a.show.panel && a.on_prompt === onPrompt && d.attrs?.[a.id]);
  if (!shown.length) return null;
  return <KeyValues rows={shown.map(a => {
    const v = d.attrs![a.id];
    const over = a.on_prompt && v.own;
    return [a.label.toLowerCase(), <span key={a.id}><Clickable link onClick={() => session().set({ edit: { attr: a.id, images: [d] } })}
      title={over ? "This image's own, over its prompt's" : undefined}>{textOf(a, v.value)}</Clickable>{over && <> <Tag tone="warn" title="This image's own, over its prompt's">Override</Tag></>}</span>];
  })} />;
}
