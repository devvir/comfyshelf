// The output folder in the status bar, only when there is something to say: its drive cannot be reached (new files
// wait in ComfyShelf's data folder meanwhile), a new folder is being set, or it could not be set. A click opens
// Settings, Library.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { StatusDef } from '../../app/status';
import { onEvent } from '../../lib/events';
import { plural } from '../../lib/format';
import { useSession } from '../../store/session';
import s from '../shell/StatusBar.module.css';

const KEY = ['output-folder'];
onEvent('output.changed', () => void queryClient.invalidateQueries({ queryKey: KEY }));
onEvent('stream.back', () => void queryClient.invalidateQueries({ queryKey: KEY }));

function OutputState() {
  const { data: o } = useQuery({ queryKey: KEY, queryFn: () => ok(client.GET('/api/library/output')), staleTime: Infinity });
  if (!o) return null;
  const [tone, text, tip] = o.error ? ['bad', 'Output folder not set', o.error]
    : o.setting != null ? ['busy', 'Moving the output folder…', `The files are moving to ${o.setting || "ComfyShelf's data folder"}. ComfyShelf restarts when they are there.`]
    : o.folder && !o.reachable ? ['bad', `Output folder not connected${o.waiting ? `, ${plural(o.waiting, 'file')} waiting` : ''}`,
      `${o.folder} cannot be reached. New files wait in ComfyShelf's data folder and are filed there when its drive is back.`]
    : [null, '', ''];
  if (!tone) return null;
  return <button type="button" className={`${s.item} ${s.link}`} title={tip} data-output={tone}
    onClick={() => useSession.getState().set({ settings: true, settingsPage: 'Library' })}>
    <span className={s.dot} data-tone={tone} />{text}
  </button>;
}

export const status: StatusDef[] = [{ id: 'output', order: 15, side: 'start', View: OutputState, phone: 'line' }];
