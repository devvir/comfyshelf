// A machine with several cards, in the Manager: each card with its engine (running or not, its log, Stop and Start),
// and the choice of which cards have an engine at all. A machine with one card shows none of this.
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { Button, Check, Group, SectionTitle, Table, Tag } from '../../ui';
import { cardDo, changeCards } from './actions';

type Engine = { id?: string; label: string; up: boolean };

export function Cards({ engines, busy, onLog }: { engines: Engine[]; busy: boolean; onLog: (e: { id: string; label: string }) => void }) {
  const { data: cards } = useQuery({ queryKey: ['machine-cards'], queryFn: () => ok(client.GET('/api/manager/cards')), staleTime: 60_000 });
  const [want, setWant] = useState<Set<number> | null>(null);  // the choice being made (null: as the machine is)
  if (!cards || cards.length < 2) return null;
  const used = cards.filter(c => c.used), picked = want ?? new Set(used.map(c => c.n));
  const changed = picked.size !== used.length || used.some(c => !picked.has(c.n));
  const engineOf = (n: number) => { const e = used.length === engines.length ? engines[used.findIndex(c => c.n === n)] : undefined; return e?.id ? { ...e, id: e.id } : undefined; };
  const flip = (n: number, on: boolean) => { const next = new Set(picked); if (on) next.add(n); else next.delete(n); setWant(next); };
  return <>
    <SectionTitle>Cards</SectionTitle>
    <Table data-cards>
      <tbody>
        {cards.map(c => {
          const e = c.used ? engineOf(c.n) : undefined;
          return <tr key={c.n}>
            <td><Check label={c.label} aria-label={`Use ${c.label}`} checked={picked.has(c.n)} onChange={on => flip(c.n, on)} /></td>
            <td>{!c.used ? <span className="muted">Not used</span> : e ? <Tag tone={e.up ? undefined : 'warn'}>{e.up ? 'Running' : 'Not running'}</Tag> : null}</td>
            <td data-end>{e && <Group gap="xs" justify="flex-end">
              {e.up ? <Button size="xs" disabled={busy} onClick={() => cardDo('stop', e, true)}>Stop</Button>
                : <Button size="xs" disabled={busy} onClick={() => cardDo('start', e)}>Start</Button>}
              <Button size="xs" disabled={!e.up} onClick={() => onLog(e)}>Log</Button>
            </Group>}</td>
          </tr>;
        })}
      </tbody>
    </Table>
    {changed && <Group mt="sm" gap="sm">
      <Button tone="primary" disabled={busy || !picked.size} onClick={async () => { if (await changeCards([...picked].sort(), cards.filter(c => picked.has(c.n)).map(c => c.label))) setWant(null); }}>Use these cards</Button>
      <Button onClick={() => setWant(null)}>Cancel</Button>
      {!picked.size && <span className="muted">Pick at least one card.</span>}
    </Group>}
  </>;
}
