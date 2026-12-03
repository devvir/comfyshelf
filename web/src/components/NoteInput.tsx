// A few words of your own on a model, LoRA or prompt (seen only in their tabs).
import { useEffect, useState } from 'react';
import { TextInput } from '@mantine/core';
import { put } from '../api/client';
import { toastError } from './notify';

export function NoteInput({ kind, name, note }: { kind: string; name: string; note: string }) {
  const [v, setV] = useState(note || ''), [saved, setSaved] = useState(false);
  useEffect(() => setV(note || ''), [note]);
  const save = async () => {
    if (v.trim() === (note || '')) return;
    try { await put('/api/notes', { kind, name, note: v }); setSaved(true); } catch (e) { toastError(e); }
  };
  return <TextInput size="xs" value={v} maxLength={120} placeholder="note" title={v} onChange={e => { setV(e.currentTarget.value); setSaved(false); }}
    onBlur={save} onKeyDown={e => { if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
    styles={saved ? { input: { borderColor: 'var(--cs-acc)' } } : undefined} />;
}
