// New task's Sound row, for a workflow that takes a sound file (a voice, a song): the file is kept by the server as
// it is chosen, and the task is queued with it.
import { useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { Button, FormRow, Group, Text, toastError } from '../../ui';

export interface Sound { id: string; label: string }
const ACCEPT = 'audio/*,.mp3,.wav,.flac,.ogg,.opus,.m4a,.aac';

async function keep(f: File): Promise<Sound> {
  const r = await fetch(`/api/sounds?${new URLSearchParams({ name: f.name })}`, { method: 'POST', body: f, headers: { 'content-type': f.type || 'application/octet-stream' } });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(typeof body.detail === 'string' ? body.detail : `${r.status} ${r.statusText}`, r.status);
  return body as Sound;
}

export function SoundRow({ value, onChange }: { value: Sound | null; onChange: (s: Sound) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [sending, setSending] = useState(false);
  const chosen = async (f?: File) => {
    if (!f) return;
    setSending(true);
    try { onChange(await keep(f)); } catch (e) { toastError(e); }
    setSending(false);
  };
  return <FormRow label="Sound" tip="The voice or the song the video is made to. MP3, WAV, FLAC, OGG, Opus, M4A or AAC.">
    <Group gap={8} wrap="nowrap">
      <Button size="compact-sm" loading={sending} onClick={() => input.current?.click()}>{value ? 'Change...' : 'Choose a file...'}</Button>
      <Text size="sm" c={value ? undefined : 'dimmed'} truncate>{value ? value.label : 'None chosen'}</Text>
      <input ref={input} type="file" hidden accept={ACCEPT} aria-label="Sound file"
        onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; void chosen(f); }} />
    </Group>
  </FormRow>;
}
