// A filter's "All values" window: every value, searched on the server, picked like in the sidebar.
import { useState } from 'react';
import { Group, Text } from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { useFacetValues } from '../../api/queries';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { ChipToggle, Dialog, Hint, TextField } from '../../ui';
import { FilterEntry } from './FilterItems';
import { LABELS } from './Sidebar';
import s from './Sidebar.module.css';

function List({ k, unnamed, setUnnamed }: { k: string; unnamed: boolean; setUnnamed: (v: boolean) => void }) {
  const [q, setQ] = useState('');
  const [dq] = useDebouncedValue(q, 200);
  const { data, isFetching } = useFacetValues(k, dq.trim(), unnamed);
  const n = useUi(u => (u.f[k] || []).length);
  return <>
    <Group gap="sm" mb="sm">
      <TextField data-autofocus placeholder="Search" value={q} onChange={setQ} style={{ flex: 1 }} />
      {k === 'prompt' && <ChipToggle checked={unnamed} onChange={setUnnamed}>Unnamed only</ChipToggle>}
      <Text size="sm" c="dimmed">{n} selected</Text>
    </Group>
    <div className={k === 'prompt' ? s.plist : s.chips} data-list={k} style={{ opacity: isFetching ? .55 : 1, transition: 'opacity .15s' }}>
      {data?.items.map(o => <FilterEntry key={String(o.value)} k={k} o={o} wide searching={!!dq.trim()} />)}
      {data && !data.items.length && <small className="muted">no match</small>}
      {data && data.total > data.items.length && <small className="muted">{data.total - data.items.length} more: refine the search</small>}
    </div>
  </>;
}

export function ListModal() {
  const list = useSession(s => s.list), set = useSession(s => s.set);
  return (
    <Dialog opened={!!list} onClose={() => set({ list: null })} title={list ? LABELS[list.key] : ''} size="xl">
      <div style={{ maxHeight: '70vh', overflow: 'auto' }}>
        {list && <List k={list.key} unnamed={list.unnamed} setUnnamed={v => set({ list: { ...list, unnamed: v } })} />}
        <Hint mt="md">Click selects · Ctrl+click adds · Shift+click range{list?.key === 'prompt' ? ' · Double-click: name it' : ''}</Hint>
      </div>
    </Dialog>
  );
}
