// The machine's processors and memory in the status bar. Read once, then kept by what the server says at each new
// read ('machine.load'): the page does not ask again. Off in Settings, ComfyUI, Machine.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient, usePref } from '../../api/queries';
import { onEvent } from '../../lib/events';
import type { components } from '../../api/schema';
import { Meter } from '../../ui';
import s from './Load.module.css';

type Load = components['schemas']['MachineLoad'];
const KEY = ['machine'];

onEvent('machine.load', e => queryClient.setQueryData<Load>(KEY, { on: true, ...(e.data as Omit<Load, 'on'>) }));
onEvent('stream.back', () => void queryClient.invalidateQueries({ queryKey: KEY }));

const gb = (bytes: number) => bytes / 2 ** 30;
const amount = (bytes: number) => gb(bytes).toFixed(gb(bytes) < 10 ? 1 : 0);

export function MachineLoad() {
  const set = usePref<boolean>('comfy.machine.load');  // the setting as just changed here, before the server is asked again
  const { data } = useQuery({ queryKey: KEY, queryFn: () => ok(client.GET('/api/machine')), staleTime: Infinity });
  if (!data || !(set ?? data.on) || !data.ram_total || data.ram_used == null) return null;
  return <span className={s.load} aria-label="Machine">
    <Meter label="CPU" value={data.cpu ?? null} title="Processors in use" />
    <Meter label="RAM" value={100 * data.ram_used / data.ram_total} chars={10} text={`${amount(data.ram_used)}/${amount(data.ram_total)} GB`}
      title="Memory in use" />
    {!!data.swap_total && <Meter label="Swap" value={100 * (data.swap_used ?? 0) / data.swap_total} high={50}
      chars={10} text={`${amount(data.swap_used ?? 0)}/${amount(data.swap_total)} GB`} title="Swap in use" />}
  </span>;
}
