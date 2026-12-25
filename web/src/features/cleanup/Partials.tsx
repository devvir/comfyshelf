// Library > Clean up, for root: downloads that stopped and were never finished. Their .part files stay in the models
// folder for a Retry, often several GB each; here they are listed and deleted.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import { bytes, count } from '../../lib/format';
import { ask, Button, SectionTitle, Text, toast, toastError } from '../../ui';
import s from './CleanupView.module.css';

const KEY = ['partials'];

async function deleteAll(n: number, size: number) {
  if (!await ask({ title: 'Delete unfinished downloads?', message: `${count(n)} unfinished ${n === 1 ? 'download' : 'downloads'} (${bytes(size)}) will be deleted. A download started again begins from the start.`, action: 'Delete', danger: true })) return;
  try {
    const gone = await ok(client.DELETE('/api/manager/partials'));
    toast(`Deleted ${count(gone.n)} unfinished ${gone.n === 1 ? 'download' : 'downloads'}.`);
  } catch (e) { toastError(e); }
  await queryClient.invalidateQueries({ queryKey: KEY });
}

export function Partials() {
  const { data } = useQuery({ queryKey: KEY, queryFn: () => ok(client.GET('/api/manager/partials')), staleTime: 0 });
  if (!data) return null;
  const size = data.reduce((t, f) => t + f.size, 0);
  return <section className={s.kind} aria-label="Unfinished downloads">
    <SectionTitle apart>Unfinished downloads<Button size="compact-xs" tone="danger" disabled={!data.length} onClick={() => deleteAll(data.length, size)}>
      {data.length ? `Delete ${count(data.length)} (${bytes(size)})` : 'None'}</Button></SectionTitle>
    <Text size="xs" c="dimmed">Model downloads that stopped and were not finished.</Text>
    {data.length > 0 && <div className={s.names}>{data.slice(0, 50).map(f => <span key={f.folder + '/' + f.name} className={s.name}>{f.folder}/{f.name} · {bytes(f.size)}</span>)}
      {data.length > 50 && <span className={s.more}>{count(data.length - 50)} more</span>}</div>}
  </section>;
}
