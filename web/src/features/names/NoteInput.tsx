// A few words of your own on a model, LoRA or prompt (seen only in their tabs).
import { put } from '../../api/client';
import { InlineEdit } from '../../ui';

export function NoteInput({ kind, name, note }: { kind: string; name: string; note: string }) {
  return <InlineEdit value={note || ''} maxLength={120} placeholder="note" save={v => put('/api/notes', { kind, name, note: v })} />;
}
