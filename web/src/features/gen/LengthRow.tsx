// How long a video is, and whether it is made in one go or in parts (length.ts). A longer one goes over to parts by
// itself; a way picked by hand stays.
import { useState } from 'react';
import type { GenTemplate } from '../../api/types';
import { FormRow, Group, NumberField, Segmented, Text } from '../../ui';
import { secondsOf, wayFor, type Way } from './length';

/** seconds: as they are now (null: they vary). onChange(way, seconds). */
export function LengthRow({ length: l, parts, seconds, onChange }: {
  length: NonNullable<GenTemplate['length']>; parts: number | null; seconds: number | null; onChange: (way: Way, seconds: number) => void }) {
  const [picked, setPicked] = useState<Way | null>(null);
  const now = l.way === 'parts' && parts ? secondsOf(l.in_parts, parts) : seconds;
  const top = secondsOf(l.in_parts, l.in_parts.max);
  const go = (way: Way, s: number) => { if (way !== l.way || s !== now) onChange(way, s); };
  return <FormRow label="Length"><Group gap={8} wrap="wrap">
    <Group gap={6} wrap="nowrap">
    <NumberField w={90} min={1} max={Math.floor(top)} step={1} decimalScale={1} value={now == null ? '' : Math.round(now * 10) / 10} placeholder={now == null ? 'Varies' : undefined} aria-label="Seconds"
      onCommit={v => { const s = Number(v); if (s > 0 && s !== Math.round((now ?? 0) * 10) / 10) go(wayFor(l, Math.min(s, top), picked), Math.min(s, top)); }} />
    <Text size="sm" c="dimmed">seconds</Text></Group>
    <Segmented size="xs" aria-label="How it is made" value={l.way} data={[{ value: 'one_go', label: 'In one go' }, { value: 'parts', label: 'In parts' }]}
      onChange={v => { const way = v as Way; setPicked(way); go(way, way === 'one_go' ? Math.min(now ?? l.most, l.most) : Math.max(now ?? l.most, secondsOf(l.in_parts, 2))); }} />
    {l.way === 'parts' && parts && <Group gap={6} wrap="nowrap">
      <NumberField kind="int" w={80} min={l.in_parts.min} max={l.in_parts.max} value={parts} aria-label="Parts"
        onChange={v => { const n = Math.round(Number(v)); if (n >= l.in_parts.min && n <= l.in_parts.max && n !== parts) { setPicked('parts'); go('parts', secondsOf(l.in_parts, n)); } }} />
      <Text size="sm" c="dimmed">{parts === 1 ? 'part' : 'parts'}</Text></Group>}
  </Group></FormRow>;
}
