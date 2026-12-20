// A machine with several cards (root): what each card's engine is doing, in a strip over the Queue, and Run on, which
// keeps waiting jobs for one card. A machine with one card shows neither.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { K } from '../../api/keys';
import { queryClient, refresh } from '../../api/queries';
import type { QueueData } from '../../api/types';
import { Group, IconButton, type MenuEntry, Tag, Text, toastError } from '../../ui';
import { cardDo } from '../manager/actions';
import s from './QueueView.module.css';

const KEY = ['engines'];
const read = () => ok(client.GET('/api/engines'));
type Card = Awaited<ReturnType<typeof read>>[number];

/** The machine's cards, when there are several and the user is root (else none). */
export const useCards = (root: boolean) => useQuery({ queryKey: KEY, queryFn: read, enabled: root, refetchInterval: 3000, staleTime: 0 }).data?.filter((_, __, all) => all.length > 1) ?? [];
const cardsNow = () => { const all = queryClient.getQueryData<Card[]>(KEY) ?? []; return all.length > 1 ? all : []; };

const STATE: Record<string, string> = { running: 'Running', idle: 'Idle', aside: 'Set aside', silent: 'Not answering', stopped: 'Stopped' };
const gb = (bytes: number) => (bytes / 2 ** 30).toFixed(bytes < 10 * 2 ** 30 ? 1 : 0);
const short = (file: string) => file.split('/').pop()!.replace(/\.(safetensors|ckpt|gguf|pt)$/, '');

/** Every card on one job (experimental, a setting): on, and whether a job could be given every card now. */
const useSpeed = (on: boolean) => useQuery({ queryKey: [...KEY, 'speed'], queryFn: () => ok(client.GET('/api/engines/speed')), enabled: on, refetchInterval: 15_000, staleTime: 0 }).data;

/** Each card and what it is doing. */
export function CardStrip({ cards }: { cards: Card[] }) {
  const speed = useSpeed(cards.length > 1);
  if (!cards.length) return null;
  return <Group gap="lg" className={s.cards} role="list" aria-label="Cards">
    {cards.map(c => <span key={c.id} role="listitem" data-card-state={c.state}
      title={c.state === 'aside' ? c.why || undefined : c.models?.length ? `Loaded: ${c.models.map(short).join(', ')}` : undefined}>
      <Tag>{c.label}</Tag> <Text span size="sm" c={c.state === 'aside' || c.state === 'silent' ? 'red' : 'dimmed'}>{STATE[c.state] ?? c.state}{c.state === 'aside' && c.again_in != null ? ` for ${Math.max(1, c.again_in)} s` : ''}{c.state !== 'stopped' && c.free != null && c.total ? ` · ${gb(c.free)} of ${gb(c.total)} GB free` : ''}</Text>
      {c.state === 'stopped' ? <IconButton icon="play" iconSize={14} size={22} label={`Start ${c.label}`} onClick={() => cardDo('start', c)} />
        : <IconButton icon="stop" iconSize={14} size={22} label={`Stop ${c.label}`} onClick={() => cardDo('stop', c, c.state === 'running')} />}
      {c.state === 'aside' && c.why && <Text span size="xs" c="dimmed" className={s.why}>{c.why}</Text>}
    </span>)}
    {speed?.on && <span role="listitem" data-speed title={speed.why || undefined}>
      <Tag>Every card</Tag> <Text span size="sm" c={speed.ready ? 'dimmed' : 'red'}>{speed.ready ? 'Ready' : 'Not available'}</Text>
    </span>}
  </Group>;
}

/** Run on: these waiting jobs run on one card, or on any again. Shown at once (api/hopeful.ts). */
async function runOn(ids: string[], card: Card | null) {
  const these = new Set(ids);
  try {
    await hopeful([over<QueueData | undefined>(K.queue, d => d && { ...d, pending: d.pending.map(j => these.has(j.id) ? { ...j, pin: card?.id ?? null, card: card?.label ?? null } : j) })],
      () => ok(client.PUT('/api/queue/pin', { body: { ids, engine: card?.id ?? null } })));
  } catch (e) { toastError(e); }
  refresh.queue();
}

/** The menu's Run on, for the jobs picked (none on a machine with one card). */
export function runOnEntries(ids: string[]): MenuEntry[] {
  const cards = cardsNow();
  return cards.length ? [{ label: 'Run on', sub: [...cards.map(c => ({ label: c.label, run: () => void runOn(ids, c) })), '-', { label: 'Any card', run: () => void runOn(ids, null) }] }] : [];
}
