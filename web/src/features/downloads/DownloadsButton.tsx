// The downloads, behind one button in the top bar, on every tab: every model download goes through the same list
// (Explore, the canvas's missing models, Enhance's missing files, Library > Model downloads). The button shows while
// a download is on its way, for a while after one ended (RECENT), and while one that failed is in the list.
import { useDownloads } from '../../api/queries';
import { bytes } from '../../lib/format';
import { Button, Icon, IconButton, PopoverButton, Text } from '../../ui';
import { useAccess } from '../access/AccessGate';
import { DownloadEnd, removeDownload } from './DownloadEnd';
import { active, DownloadProgress, held, pauseAll, resumeAll } from './pausing';
import s from './Downloads.module.css';

export { active };
const RECENT = 15 * 60;  // s: a download started this long ago and ended stays shown, done or not

export function DownloadsButton() {
  const { data: access } = useAccess();
  const may = !access?.user || !!access.user.can_download;  // nobody signed in: root on a machine of one's own
  const { data, dataUpdatedAt } = useDownloads(may);
  const now = dataUpdatedAt / 1000;  // when the list was read (every few seconds)
  const shown = (data ?? []).filter(d => held(d) || d.state === 'failed' || now - d.started < RECENT);
  if (!may || !shown.length) return null;
  const going = shown.filter(active).length, paused = shown.filter(d => d.state === 'paused').length;
  return <PopoverButton size="compact-sm" tone={going ? 'primary' : undefined} leftSection={<Icon name="download" size={14} />}
    label={`Downloads${going ? ` (${going})` : paused ? ` (${paused} paused)` : ''}`}>
    <div className={s.dls}>
      {(going || paused) ? <div className={s.dlAll}>{going  // one place: Pause all becomes Resume all where it was
        ? <Button size="compact-xs" onClick={() => void pauseAll()}>Pause all</Button>
        : <Button size="compact-xs" onClick={() => void resumeAll()}>Resume all</Button>}</div> : null}
      {shown.slice(0, 12).map(d => <div key={d.id} className={s.dl}>
        <div className={s.dlHead}><span className={s.dlName} title={`${d.folder}/${d.filename}`}>{d.filename}</span>
          <IconButton icon="close" size="sm" label={active(d) ? 'Cancel' : 'Remove'} onClick={() => removeDownload(d)} /></div>
        {held(d) ? <><DownloadProgress d={d} />
          <Text size="xs" c="dimmed">{d.state === 'paused' ? `Paused at ${bytes(d.done)}${d.total ? ` of ${bytes(d.total)}` : ''}`
            : d.total ? `${bytes(d.done)} of ${bytes(d.total)}` : 'Starting'} · {d.folder}</Text></>
          : d.state === 'done' ? <Text size="xs" c="dimmed">Done, in {d.folder}</Text> : <DownloadEnd d={d} compact />}
      </div>)}
    </div>
  </PopoverButton>;
}
