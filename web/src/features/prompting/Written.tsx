// What a language model has written so far, as it writes it (app/prompting/peek.py).
import { useEffect, useState } from 'react';
import { client, ok } from '../../api/client';
import { useEvent } from '../../lib/events';
import { Hint, TextBlock } from '../../ui';

interface Written { tokens: number; text: string }
const NOTHING: Written = { tokens: 0, text: '' };

/** One being written (its id), as far as it is: what there is already, then as its words come. */
export function useWritten(id: number | null | undefined): Written {
  const [at, set] = useState(NOTHING);
  const more = (w: Written) => set(had => w.tokens >= had.tokens ? w : had);
  useEffect(() => {
    set(NOTHING);
    if (id == null) return;
    let here = true;
    void ok(client.GET('/api/prompting/written/{rid}', { params: { path: { rid: id } } })).then(w => { if (here) more(w as Written); }).catch(() => {});  // (its next words will do)
    return () => { here = false; };
  }, [id]);
  useEvent('prompt.progress', e => { if (id != null && e.data.id === id) more({ tokens: e.data.tokens as number, text: e.data.text as string }); });
  return at;
}

/** Its words, the last ones in view, and how many tokens there are. fill: as tall as the place it is in. */
export function WrittenSoFar({ id, fill }: { id: number; fill?: boolean }) {
  const { tokens, text } = useWritten(id);
  return <div data-written style={{ display: 'flex', flexDirection: 'column', gap: 4, minHeight: 0, height: fill ? '100%' : 180 }}>
    <Hint>{tokens ? `Writing · ${tokens} tokens` : 'Waiting for the language model…'}</Hint>
    <TextBlock follow fill>{text}</TextBlock>
  </div>;
}
