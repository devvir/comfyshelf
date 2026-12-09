// Two images compared: side by side, with a slider, or their difference (modes/), under one zoom and pan. What
// differs between them is listed. Opened from an image's menu or the selection bar; with one image, it starts by
// picking the other: the same prompt's images first, or what the gallery shows.
import { useState } from 'react';
import { Group } from '@mantine/core';
import { useImages } from '../../api/queries';
import type { Card } from '../../api/types';
import { useSession } from '../../store/session';
import { Button, Clickable, Dialog, Hint, IconButton, Segmented, Tag } from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';
import { differences } from './diff';
import { MODES } from './modes';
import { useSharedView } from './view';
import s from './Compare.module.css';

const src = (c: Card) => c.file;
const close = () => useSession.getState().set({ compare: null });
export const compareWith = (a: Card, b: Card | null = null) => useSession.getState().set({ compare: { a, b } });

type From = 'prompt' | 'gallery';

function Picker({ a, onPick }: { a: Card; onPick: (b: Card) => void }) {
  const [from, setFrom] = useState<From>(a.prompt_hash ? 'prompt' : 'gallery');
  const same = useImages({ focus: a.prompt_hash ?? '', limit: 300 }, from === 'prompt' && !!a.prompt_hash);
  const shown = useGalleryPage(p => p.items);
  const items = (from === 'prompt' ? same.data?.items ?? [] : shown).filter(c => c.id !== a.id);
  return <div className={s.picker}>
    <Group justify="space-between">
      <b>Compare with...</b>
      <Segmented<From> data={[['prompt', 'Same prompt'], ['gallery', 'In the gallery']]} value={from} onChange={setFrom} />
    </Group>
    <div className={s.thumbs}>{items.map(c => <Clickable key={c.id} className={s.thumb} onClick={() => onPick(c)} title={differences(a, c).map(d => `${d[0]}: ${d[2]}`).join(' · ') || 'The same settings'}>
      <img src={c.thumb} alt="" loading="lazy" />
      <Hint>{differences(a, c).slice(0, 2).map(d => `${d[0]} ${d[2]}`).join(' · ') || 'same settings'}</Hint>
    </Clickable>)}</div>
    {!items.length && <Hint>{from === 'prompt' && same.isFetching ? 'Loading images...' : 'No other image here'}</Hint>}
  </div>;
}

export function CompareWindow() {
  const req = useSession(x => x.compare);
  const [modeId, setModeId] = useState(MODES[0].id);
  const [opts, setAll] = useState<Record<string, Record<string, number>>>({});
  const view = useSharedView();
  if (!req) return null;
  const { a, b } = req;
  const mode = MODES.find(m => m.id === modeId) ?? MODES[0];
  const o = { ...mode.opts, ...opts[mode.id] };
  const props = b && { a, b, src, view, opts: o, setOpts: (p: Record<string, number>) => setAll(x => ({ ...x, [mode.id]: { ...o, ...p } })) };
  const diffs = b ? differences(a, b) : [];
  return <Dialog opened onClose={close} title="Compare" fullScreen flush>
    <div className={s.window}>
      {props ? <>
        <div className={s.bar}>
          <Segmented data={MODES.map(m => [m.id, m.label] as [string, string])} value={mode.id} onChange={setModeId} />
          {mode.Controls && <mode.Controls {...props} />}
          <span className={s.diffs}>{diffs.length ? diffs.map(([k, x, y]) => <Tag key={k} title={`A: ${x}\nB: ${y}`}>{k}: {x} → {y}</Tag>) : <Hint>The same settings</Hint>}</span>
          <Group gap={4}>
            <IconButton icon="minus" label="Zoom out" onClick={() => view.zoom(1 / 1.5)} />
            <IconButton icon="plus" label="Zoom in" onClick={() => view.zoom(1.5)} />
            <Button size="xs" onClick={view.reset} disabled={view.view.s === 1}>Fit</Button>
            <Button size="xs" onClick={() => compareWith(b!, a)}>Swap</Button>
            <Button size="xs" onClick={() => compareWith(a)}>Another B...</Button>
          </Group>
        </div>
        <div className={s.stage}><mode.View {...props} /></div>
      </> : <Picker a={a} onPick={c => compareWith(a, c)} />}
    </div>
  </Dialog>;
}
