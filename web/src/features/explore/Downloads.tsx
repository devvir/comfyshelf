// The downloads on their way (and the last ones done), behind a button in the Explorer's toolbar.
import { Text } from '@mantine/core';
import { errorText } from '../../api/client';
import { Icon, IconButton, PopoverButton, ProgressBar, toast } from '../../ui';
import { cancelDownload, size, type Download } from './api';
import s from './Explore.module.css';

export const active = (d: Download) => d.state === 'queued' || d.state === 'downloading';

export function Downloads({ list }: { list: Download[] }) {
  const going = list.filter(active).length;
  return <PopoverButton size="compact-sm" tone={going ? 'primary' : undefined} leftSection={<Icon name="download" size={14} />} label={`Downloads${going ? ` (${going})` : ''}`}>
      {list.length === 0 ? <Text size="sm" c="dimmed">Nothing downloaded yet.</Text> : <div className={s.dls}>
        {list.slice(0, 12).map(d => <div key={d.id} className={s.dl}>
          <div className={s.dlHead}><span className={s.dlName} title={`${d.folder}/${d.filename}`}>{d.filename}</span>
            {active(d) && <IconButton icon="close" size="sm" label="Cancel" onClick={() => cancelDownload(d.id).catch(e => toast(errorText(e)))} />}</div>
          {active(d) ? <><ProgressBar value={d.total ? d.done / d.total * 100 : 0} animated={!d.total} />
            <Text size="xs" c="dimmed">{d.total ? `${size(d.done)} of ${size(d.total)}` : 'Starting…'} · {d.folder}</Text></>
            : <Text size="xs" c={d.state === 'failed' ? 'red' : 'dimmed'}>{d.state === 'done' ? `In ${d.folder}` : d.state === 'failed' ? d.error || 'Failed' : 'Cancelled'}</Text>}
        </div>)}
      </div>}
  </PopoverButton>;
}
