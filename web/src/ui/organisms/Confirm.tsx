// Asking before something you'd regret: ask() opens a small window and resolves true (the action) or false
// (Cancel, Esc, the ×, a click outside); askText() asks for a text (a name). One host (ConfirmHost, mounted
// once) shows them, one at a time.
import { useState, useSyncExternalStore } from 'react';
import { Group, Text } from '@mantine/core';
import { Button, TextField } from '../atoms';
import { Dialog } from './Dialog';

export interface Ask {
  title: string;
  message?: React.ReactNode;
  action: string;       // the button that goes ahead ("Delete", "Cancel jobs")
  danger?: boolean;     // it removes or throws something away
  cancel?: string;      // the other button: "Cancel" unless the action is a cancelling ("Keep")
  input?: { label: string; value: string };  // a text to give (askText)
}

let open: (Ask & { done: (ok: boolean) => void }) | null = null;
let text = '';
const subs = new Set<() => void>();
const emit = () => subs.forEach(f => f());

/** Resolves true when the action is chosen. A second question waits for the first. */
export function ask(q: Ask): Promise<boolean> {
  return new Promise(resolve => {
    // closed, it stays "asking" until this event is over: the Esc that answered it isn't also another window's Esc
    const show = () => { open = { ...q, done: ok => { resolve(ok); setTimeout(() => { open = null; emit(); }); } }; emit(); };
    if (!open) show(); else { const wait = () => { if (!open) { subs.delete(wait); show(); } }; subs.add(wait); }
  });
}

/** A text to give (a name...): resolves with it, or null when cancelled or left empty. */
export async function askText(q: Ask & { input: { label: string; value: string } }): Promise<string | null> {
  text = q.input.value;
  const ok = await ask(q);
  return ok && text.trim() ? text.trim() : null;
}

/** A question is open (keys elsewhere leave Esc and Enter to it). */
export const asking = () => !!open;

export function ConfirmHost() {
  const q = useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f); }, () => open);
  return <Dialog opened={!!q} onClose={() => q?.done(false)} size={420} title={q?.title ?? ''} onTop>
    {q && <form onSubmit={e => { e.preventDefault(); q.done(true); }} data-confirm>
      {q.message && <Text component="div" size="sm" c="dimmed" mb="lg">{q.message}</Text>}
      {q.input && <AskInput label={q.input.label} />}
      <Group justify="flex-end" gap="sm">
        <Button onClick={() => q.done(false)}>{q.cancel ?? 'Cancel'}</Button>
        <Button type="submit" tone={q.danger ? 'danger' : 'primary'} data-autofocus>{q.action}</Button>
      </Group>
    </form>}
  </Dialog>;
}

function AskInput({ label }: { label: string }) {
  const [v, setV] = useState(text);
  return <TextField label={label} value={v} mb="lg" data-autofocus onChange={x => { text = x; setV(x); }} />;
}
