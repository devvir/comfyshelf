// The side panel: one image (its prompts and graph load only here), or the task running in ComfyUI.
import { useEffect, useRef, useState } from 'react';
import { ActionIcon, Anchor, Autocomplete, Button, Group, Text, Tooltip, UnstyledButton } from '@mantine/core';
import { get } from '../../api/client';
import { useImage, useTask } from '../../api/queries';
import type { Card, ImageDetail } from '../../api/types';
import { num } from '../../lib/format';
import { useSession } from '../../store/session';
import { focusOn, ui, useUi } from '../../store/ui';
import { Resizer, clamp } from '../../components/Resizer';
import { Zoomable } from '../../components/Zoomable';
import { Icon } from '../../components/Icon';
import { copy, toast, toastError } from '../../components/notify';
import { AliasText } from '../../components/AliasText';
import { axisLabel } from '../../lib/compare';
import { closeDetail, imageMenu, rateItems, setFilters, walk } from '../gallery/actions';
import { galleryItems, useGalleryPage } from '../gallery/useGallery';
import { saveAlias } from '../names/aliases';
import { useAliasOptions } from '../names/useAliasOptions';
import { cancelTask } from '../preview/comfy';
import { usePreviewUrl } from '../preview/LivePreview';
import { setDetailZoom } from './zoomRef';
import s from './DetailPanel.module.css';

type KV = [string, string, string?][];
const settingsKv = (d: any): KV => [['steps (S)', num(d.steps)], ['seed (Z)', num(d.seed)], ['cfg', num(d.cfg)],
  ...(d.guidance != null ? [['guidance', num(d.guidance)] as [string, string]] : []), ...(d.shift != null ? [['shift', num(d.shift)] as [string, string]] : []),
  ['sampler', String(d.sampler ?? '—')], ['scheduler', String(d.scheduler ?? '—')], ['denoise', num(d.denoise)]];

const Kv = ({ kv }: { kv: KV }) => <dl className={s.kv}>{kv.map(([k, v, tip]) => <div key={k} style={{ display: 'contents' }}><dt>{k}</dt><dd title={tip || undefined}>{v}</dd></div>)}</dl>;

/** Stars: click one to give that many, the same again to take them off. Predicted ones (outlined) until you give yours. */
function StarPicker({ it }: { it: Card }) {
  const n = it.stars, auto = it.auto || 0;
  return <Group gap={2} className={s.rate} role="group" aria-label="Stars">
    {[1, 2, 3, 4, 5].map(k => <UnstyledButton key={k} className={s.star} data-on={k <= n || undefined} data-auto={(!n && k <= auto) || undefined}
      title={`${k === n ? 'Remove stars' : k === auto && !n ? 'Confirm' : '★'.repeat(k)} (${k})`} onClick={() => rateItems([it], k)}>★</UnstyledButton>)}
    {!n && auto > 0 && <Text size="xs" c="dimmed" ml={6}>predicted</Text>}
  </Group>;
}

/** The prompt's hash (focus it in the gallery), copy, and its alias. */
function HashRow({ hash, alias }: { hash: string; alias: string | null }) {
  const show = () => {
    const nav = useGalleryPage.getState().nav;
    if (!nav.some(p => p.hash === hash)) return toast(ui().mode === 'compare' ? `Only one ${axisLabel(ui().x)} for this prompt` : 'Not in these filters');
    focusOn({ focus: hash });
  };
  return <Group gap={6}>
    <Tooltip label="Show this prompt"><UnstyledButton className="hash" onClick={show}>#{hash.slice(0, 8)}</UnstyledButton></Tooltip>
    <Tooltip label="Copy hash"><ActionIcon variant="subtle" color="gray" size="sm" aria-label="Copy hash" onClick={() => copy(hash, 'Hash')}><Icon name="copy" size={15} /></ActionIcon></Tooltip>
    {alias ? <AliasText alias={alias} className="alias" /> : <span className={s.tag}>unnamed</span>}
  </Group>;
}

function AliasSave({ d }: { d: ImageDetail }) {
  const [v, setV] = useState(d.prompt_alias || ''), [saved, setSaved] = useState(false);
  const options = useAliasOptions();
  useEffect(() => { setV(d.prompt_alias || ''); setSaved(false); }, [d.id, d.prompt_alias]);
  const save = async () => {
    try { await saveAlias([d.prompt_hash!], v.trim(), [d.prompt_alias ? 'alias:' + d.prompt_alias : d.prompt_hash!]); setSaved(true); } catch (e) { toastError(e); }
  };
  return <Group gap={6} mt={6} wrap="nowrap">
    <Autocomplete style={{ flex: 1 }} size="sm" value={v} onChange={x => { setV(x); setSaved(false); }} data={options} limit={30} placeholder="alias (folder name)"
      onKeyDown={e => { if (e.key === 'Enter' && !e.defaultPrevented) save(); }} />
    <Button size="sm" onClick={save}>{saved ? 'Saved' : 'Save'}</Button>
  </Group>;
}

function Graph({ id, nodes }: { id: number; nodes: number }) {
  const [text, setText] = useState<string | null>(null);
  return <details className={s.graph} onToggle={async e => {
    if (!(e.currentTarget as HTMLDetailsElement).open || text !== null) return;
    setText('loading…');
    try { setText(JSON.stringify(await get(`/api/images/${id}/graph`), null, 1)); } catch (err) { setText(String(err)); }
  }}><summary>Full graph ({nodes} nodes)</summary><div className={s.txt}>{text}</div></details>;
}

function ImageMeta({ d, card }: { d: ImageDetail; card: Card }) {
  const set = useSession(x => x.set);
  const kv: KV = [['family', d.family_label || '—'], ...settingsKv(d),
    ['score', d.aesthetic == null ? 'not yet' : `${d.aesthetic.toFixed(2)}${d.match == null ? '' : ` · match ${d.match.toFixed(1)}`}`, 'Aesthetic (about 1-10) · prompt match'],
    ['model', d.model_alias || d.model || '—', d.model_alias ? d.model! : ''],
    ['loras', d.loras.map(l => `${l.alias || l.name} (${num(l.strength)})`).join('\n') || '—', d.loras.some(l => l.alias) ? d.loras.map(l => l.name).join('\n') : ''],
    ['size', `${d.width}×${d.height}, ${(d.size / 1048576).toFixed(1)} MB`], ['file', d.path], ['sorted as', d.target || '—'], ['sha256', d.sha256.slice(0, 16) + '…']];
  return <>
    <StarPicker it={card} />
    <Kv kv={kv} />
    {d.prompt_hash && <><h4>Prompt</h4><HashRow hash={d.prompt_hash} alias={d.prompt_alias} /><AliasSave d={d} /></>}
    <h4>Positive</h4><div className={s.txt}>{d.positive || d.parse_error || '—'}</div>
    <h4>Negative</h4><div className={s.txt}>{d.negative || '—'}</div>
    <Group gap={6}>
      <Button variant="filled" disabled={!d.has_meta} title="Or double-click the image" onClick={() => set({ gen: { image: d.id } })}>New task...</Button>
      {d.prompt_hash && <Button onClick={() => setFilters({ ...ui().f, prompt: [d.prompt_hash!] })}>Filter by this prompt</Button>}
      {d.prompt_alias && <Button onClick={() => setFilters({ ...ui().f, prompt: ['alias:' + d.prompt_alias] })}>Filter by “{d.prompt_alias}”</Button>}
      <Anchor href={d.file} target="_blank" rel="noopener" c="sky.4" size="sm">Full size</Anchor>
    </Group>
    <Graph id={d.id} nodes={d.graph_nodes} />
  </>;
}

function TaskMeta({ id }: { id: string }) {
  const { data: t, error } = useTask(id);
  const set = useSession(x => x.set);
  if (error) return <Text c="red">{String((error as Error).message)}</Text>;
  if (!t) return <Text c="dimmed">Loading…</Text>;
  const kv: KV = [['family', t.family_label], ...settingsKv(t), ['model', t.model], ['loras', (t.loras || []).map((l: any) => `${l.name} (${num(l.strength)})`).join('\n') || '—'],
    ['size', t.size || '—'], ['task', id.slice(0, 8)]];
  return <>
    <h4 style={{ marginTop: 0 }}>Running in ComfyUI</h4>
    <Kv kv={kv} />
    {t.prompt_hash && <><h4>Prompt</h4><HashRow hash={t.prompt_hash} alias={t.prompt_alias} /></>}
    <h4>Positive</h4><div className={s.txt}>{t.positive}</div>
    <h4>Negative</h4><div className={s.txt}>{t.negative || '—'}</div>
    <Group gap={6}><Button variant="filled" onClick={() => set({ gen: { task: id } })}>New task...</Button>
      <Button color="red" variant="light" onClick={() => cancelTask(id)}>Cancel task</Button></Group>
  </>;
}

export function DetailPanel() {
  const target = useSession(x => x.detail), set = useSession(x => x.set);
  const dw = useUi(u => u.dw), mw = useUi(u => u.mw), setUi = useUi(u => u.set);
  const imageId = target?.kind === 'image' ? target.id : null;
  const { data: d } = useImage(imageId);
  const items = useGalleryPage(p => p.items);
  const preview = usePreviewUrl();
  const panel = useRef<HTMLDivElement>(null);
  const zoom = useRef<import('./zoomRef').ZoomApi>(null);
  useEffect(() => { setDetailZoom(target ? zoom.current : null); return () => setDetailZoom(null); }, [target, d]);
  // the live preview sits left of the panel while it is open, so it never covers its buttons
  useEffect(() => {
    const el = panel.current;
    const dock = () => document.documentElement.style.setProperty('--dright', target && el && innerWidth > 800 ? el.offsetWidth + 'px' : '0px');
    dock();
    if (!el) return;
    const ro = new ResizeObserver(dock); ro.observe(el);
    return () => { ro.disconnect(); document.documentElement.style.setProperty('--dright', '0px'); };
  }, [target]);
  if (!target) return null;
  const card = d && (items.find(x => x.id === d.id) || d);
  const width = Math.min(dw, innerWidth), metaW = clamp(mw, 240, width - 240);
  const src = target.kind === 'task' ? preview : d ? d.file : null;  // the previous image until the next one is read
  return (
    <aside ref={panel} className={s.panel} aria-label="Image details" style={{ width, gridTemplateColumns: `minmax(0,1fr) 6px ${metaW}px` }}>
      <Resizer className={s.edge} label="Resize panel" get={() => panel.current?.offsetWidth || dw} set={w => setUi({ dw: clamp(w, 560, innerWidth) })} reset={980} sign={-1} />
      <Zoomable ref={zoom} src={src} className={s.img} imgStyle={{ maxHeight: '100vh' }}
        onDoubleClick={e => { if ((e.target as Element).closest('[data-nozoom]')) return; set({ gen: target.kind === 'task' ? { task: target.id } : { image: target.id } }); }}
        onContextMenu={e => {  // the same menu as its card, for this image alone
          const it = imageId != null ? galleryItems().find(x => x.id === imageId) || d : null;
          if (it) { e.preventDefault(); imageMenu(it, [it], e.clientX, e.clientY); }
        }}>
        <Group gap={6} className={s.nav} data-nozoom>
          {target.kind === 'image' && <>
            <Tooltip label="Previous (←)"><ActionIcon variant="default" size={34} aria-label="Previous" onClick={() => walk('left', false)}><Icon name="prev" /></ActionIcon></Tooltip>
            <Tooltip label="Next (→)"><ActionIcon variant="default" size={34} aria-label="Next" onClick={() => walk('right', false)}><Icon name="next" /></ActionIcon></Tooltip>
          </>}
          <Button size="sm" onClick={closeDetail} title="Close (Esc)">Close</Button>
        </Group>
      </Zoomable>
      <Resizer label="Resize details" get={() => metaW} set={w => setUi({ mw: clamp(w, 240, width - 240) })} reset={340} sign={-1} />
      <div className={s.meta}>{target.kind === 'task' ? <TaskMeta id={target.id} /> : d && card ? <ImageMeta d={d} card={card} /> : <Text c="dimmed">Loading…</Text>}</div>
    </aside>
  );
}
