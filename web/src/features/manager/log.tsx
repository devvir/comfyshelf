// The engine's log in the bottom panel: what ComfyUI has said lately. On a machine with several engines, one at a
// time, picked above the text. Read when it has new lines ('engine.log').
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY, useEngine } from '../../api/queries';
import type { LogDef } from '../../app/logs';
import { useEvent } from '../../lib/events';
import { useSession } from '../../store/session';
import { Segmented, TextBlock } from '../../ui';

function EngineLog() {
  const { data: e } = useEngine(false);
  const cards = (e?.running.cards ?? []).filter(c => c.id) as { id: string; label: string }[];
  const picked = useSession(s => s.logEngine), set = useSession(s => s.set);
  const engine = cards.some(c => c.id === picked) ? picked : cards[0]?.id ?? '';
  const { data, error, refetch } = useQuery({ queryKey: ['engine-log', engine],
    queryFn: () => ok(client.GET('/api/manager/engine-log', { params: { query: engine ? { engine } : {} } })), staleTime: 0, refetchInterval: SAFETY });
  useEvent('engine.log', ev => { if (ev.data.engine === (engine || 'gpu0')) void refetch(); });
  return <>
    {cards.length > 1 && <Segmented size="xs" mb={6} data={cards.map(c => [c.id, c.label] as [string, string])} value={engine}
      onChange={v => set({ logEngine: v })} aria-label="Engine" />}
    <TextBlock fill follow>{error ? String((error as Error).message) : data?.text.split('\n').slice(-600).join('\n') ?? ''}</TextBlock>
  </>;
}

export const logs: LogDef[] = [{ id: 'engine', label: 'Engine log', order: 20, View: EngineLog, root: true }];
