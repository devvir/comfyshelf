// Asking before something you'd regret: ask() opens a small window and resolves true (the action) or false
// (Cancel, Esc, the ×, a click outside); askText() asks for a text (a name); choose() offers a second way ahead
// (Save, or Close anyway). One host (ConfirmHost, mounted once) shows them, one at a time.
import { useState, useSyncExternalStore } from 'react';
import { Group, Text } from '@mantine/core';
import { Button, TextArea, TextField } from '../atoms';
import { Dialog } from './Dialog';
import { asking, setAsking } from './overlay';

export interface Ask {
  title: string;
  message?: React.ReactNode;
  action: string;       // the button that goes ahead ("Delete", "Cancel jobs")
  danger?: boolean;     // it removes or throws something away
  cancel?: string | null;  // the other button: "Cancel" unless the action is a cancelling ("Keep"); null: none (there is nothing to go back on)
  input?: { label: string; value: string; multiline?: boolean };  // a text to give (askText); multiline: a text area
  other?: string;       // a second way ahead, beside Cancel (choose)
}

type Answer = boolean | 'other';
let open: (Ask & { done: (ok: Answer) => void }) | null = null;
let text = '';
const subs = new Set<() => void>();
const emit = () => { setAsking(!!open); subs.forEach(f => f()); };

/** Resolves true when the action is chosen. A second question waits for the first. */
export function ask(q: Ask): Promise<boolean> {
  return answer(q).then(a => a === true);
}

/** The action ('action'), the other way ahead ('other'), or neither (null: Cancel, Esc, the ×). */
export async function choose(q: Ask & { other: string }): Promise<'action' | 'other' | null> {
  const a = await answer(q);
  return a === true ? 'action' : a === 'other' ? 'other' : null;
}

function answer(q: Ask): Promise<Answer> {
  return new Promise(resolve => {
    // closed, it stays "asking" until this event is over: the Esc that answered it isn't also another window's Esc
    const show = () => { open = { ...q, done: ok => { resolve(ok); setTimeout(() => { open = null; emit(); }); } }; emit(); };
    if (!open) show(); else { const wait = () => { if (!open) { subs.delete(wait); show(); } }; subs.add(wait); }
  });
}

/** A text to give (a name...): resolves with it, or null when cancelled or left empty. */
export async function askText(q: Ask & { input: { label: string; value: string; multiline?: boolean } }): Promise<string | null> {
  text = q.input.value;
  const ok = await ask(q);
  return ok && text.trim() ? text.trim() : null;
}

export { asking };

export function ConfirmHost() {
  const q = useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f); }, () => open);
  return <Dialog opened={!!q} onClose={() => q?.done(false)} size={420} title={q?.title ?? ''} onTop>
    {q && <form onSubmit={e => { e.preventDefault(); q.done(true); }} data-confirm>
      {q.message && <Text component="div" size="sm" c="dimmed" mb="lg">{q.message}</Text>}
      {q.input && <AskInput label={q.input.label} multiline={q.input.multiline} />}
      <Group justify="flex-end" gap="sm">
        {q.cancel !== null && <Button onClick={() => q.done(false)}>{q.cancel ?? 'Cancel'}</Button>}
        {q.other && <Button tone="danger" onClick={() => q.done('other')}>{q.other}</Button>}
        <Button type="submit" tone={q.danger ? 'danger' : 'primary'} data-autofocus>{q.action}</Button>
      </Group>
    </form>}
  </Dialog>;
}

function AskInput({ label, multiline }: { label: string; multiline?: boolean }) {
  const [v, setV] = useState(text);
  const change = (x: string) => { text = x; setV(x); };
  return multiline ? <TextArea label={label} value={v} mb="lg" minRows={3} maxRows={8} data-autofocus onChange={change} />
    : <TextField label={label} value={v} mb="lg" data-autofocus onChange={change} />;
}
