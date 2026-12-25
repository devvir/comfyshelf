// The disks ComfyShelf uses, in the status bar: the fullest one as a gauge, every one of them on hover. Read once,
// then kept by what the server says when one changes ('machine.disks').
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { onEvent } from '../../lib/events';
import { bytes } from '../../lib/format';
import { Meter, Tip } from '../../ui';
import s from './Load.module.css';

type Disk = components['schemas']['Disk'];
const KEY = ['disks'];
onEvent('machine.disks', e => queryClient.setQueryData<Disk[]>(KEY, (e.data as { disks: Disk[] }).disks));
onEvent('stream.back', () => void queryClient.invalidateQueries({ queryKey: KEY }));

const used = (d: Disk) => d.total ? 100 * (1 - d.free / d.total) : 0;
/** A disk in words: what is on it, and how much is free. */
export const diskText = (d: Disk) => `${d.holds.join(', ')}: ${bytes(d.free)} free of ${bytes(d.total)}`;

export function Disks() {
  const { data } = useQuery({ queryKey: KEY, queryFn: () => ok(client.GET('/api/machine/disks')), staleTime: Infinity });
  if (!data?.length) return null;
  const top = data[0];  // the fullest (the server's order)
  return <Tip label={<span className={s.lines}>{data.map(d => <span key={d.holds.join()}>{diskText(d)}</span>)}</span>}>
    <span className={s.load} aria-label="Disks">
      <Meter label="Disk" value={used(top)} text={`${bytes(top.free)} free`} chars={12} />
    </span>
  </Tip>;
}
