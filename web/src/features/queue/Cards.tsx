// A machine with several cards (root): what each card's engine is doing, in a strip over the Queue, and Run on, which
// keeps waiting jobs for one card. A machine with one card shows neither.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { hopeful, over } from '../../api/hopeful';
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { SAFETY, queryClient, refresh } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';
import { shortName } from '../../lib/format';
import type { QueueData } from '../../api/types';
import { Group, IconButton, type MenuEntry, Tag, Text, toastError } from '../../ui';
import { cardDo } from '../manager/actions';
import s from './QueueView.module.css';

const KEY = ['engines'];
const read = () => ok(client.GET('/api/engines'));
type Card = Awaited<ReturnType<typeof read>>[number];

const useCardsQuery = (root: boolean) => useQuery({ queryKey: KEY, queryFn: read, enabled: root, refetchInterval: SAFETY, staleTime: 0 });
/** The machine's cards, when there are several and the user is root (else none). */
export const useCards = (root: boolean) => useCardsQuery(root).data?.filter((_, __, all) => all.length > 1) ?? [];
/** Root's cards not read yet: the strip's line is kept for them meanwhile, so the queue under it does not move when they come. */
export function useCardsComing(root: boolean) { const q = useCardsQuery(root); return root && q.isPending; }
// what the cards do changes when a job starts or ends, an engine stops or answers again, or the builder changes them
const again = gathered(() => void queryClient.invalidateQueries({ queryKey: KEY }), 200);
onEvent(['job.started', 'job.ended', 'job.queued', 'queue.changed', 'queue.empty', 'engine.back', 'engine.stopped', 'build.changed', 'stream.back'], again);
const cardsNow = () => { const all = queryClient.getQueryData<Card[]>(KEY) ?? []; return all.length > 1 ? all : []; };

const STATE: Record<string, string> = { running: 'Running', idle: 'Idle', waiting: 'Waiting for memory', aside: 'Set aside', silent: 'Not answering', stuck: 'Stuck', stopped: 'Stopped' };
const gb = (bytes: number) => (bytes / 2 ** 30).toFixed(bytes < 10 * 2 ** 30 ? 1 : 0);

/** Every card on one job (experimental, a setting): on, and whether a job could be given every card now. */
const useSpeed = (on: boolean) => useQuery({ queryKey: [...KEY, 'speed'], queryFn: () => ok(client.GET('/api/engines/speed')), enabled: on, refetchInterval: SAFETY, staleTime: 0 }).data;

/** The time now, in seconds, kept every second while on: a set-aside card's "for N s" counts down here, from when it ends. */
function useNow(on: boolean): number {
  const [now, setNow] = useState(() => Date.now() / 1000);
  useEffect(() => { if (!on) return; const t = setInterval(() => setNow(Date.now() / 1000), 1000); return () => clearInterval(t); }, [on]);
  return now;
}

/** Each card and what it is doing. */
/** Each card and what it is doing: one line of a fixed height whatever it says (what does not fit is cut short and
 * said whole on hover), so the queue under it never moves. coming: the cards are not read yet: the line is kept. */
export function CardStrip({ cards, coming = false }: { cards: Card[]; coming?: boolean }) {
  const speed = useSpeed(cards.length > 1);
  const now = useNow(cards.some(c => c.state === 'aside' && c.again != null));
  if (!cards.length) return coming ? <div className={s.cards} aria-hidden /> : null;
  return <Group gap="lg" className={s.cards} role="list" aria-label="Cards">
    {cards.map(c => {
      const says = `${STATE[c.state] ?? c.state}${c.state === 'aside' && c.again != null ? ` for ${Math.max(1, Math.round(c.again - now))} s` : ''}${c.state !== 'stopped' && c.free != null && c.total ? ` · ${gb(c.free)} of ${gb(c.total)} GB free` : ''}`;
      return <span key={c.id} role="listitem" data-card-state={c.state} className={s.card}
        title={[says, c.state === 'waiting' ? 'The jobs waiting need more of the machine\'s memory than is free while another card works.' : c.state === 'aside' || c.state === 'stuck' ? c.why : c.models?.length ? `Loaded: ${c.models.map(shortName).join(', ')}` : null].filter(Boolean).join('\n')}>
      <Tag>{c.label}</Tag> <Text span size="sm" className={s.says} c={c.state === 'aside' || c.state === 'silent' || c.state === 'stuck' ? 'red' : 'dimmed'}>{says}</Text>
      {c.state === 'stopped' ? <IconButton icon="play" iconSize={14} size={22} label={`Start ${c.label}`} onClick={() => cardDo('start', c)} />
        : <IconButton icon="stop" iconSize={14} size={22} label={`Stop ${c.label}`} onClick={() => cardDo('stop', c, c.state === 'running')} />}
      {c.state === 'aside' && c.why && <Text span size="xs" c="dimmed" className={s.why}>{c.why}</Text>}
    </span>;
    })}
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
