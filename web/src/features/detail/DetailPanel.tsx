// The side panel: one image (its prompts and graph load only here), or the task running in ComfyUI.
import { AttributeRows, JobAttributeRows } from '../attributes/Rows';
import { shownIn } from '../attributes/api';
import { useEffect, useRef, useState } from 'react';
import { Group, Text } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, useImage, useTask } from '../../api/queries';
import type { Card, ImageDetail } from '../../api/types';
import { num, dateTime, light, shortHash } from '../../lib/format';
import { session, useSession } from '../../store/session';
import { focusOn, ui, useUi } from '../../store/ui';
import {
  AliasText, Button, Clickable, Collapsible, GhostButton, IconButton, KeyValues, Link, Resizer, StarRating, Tag, TextBlock, Zoomable, clamp, copy, isPhone, toast, usePhone,
  toastError, type KeyValue,
} from '../../ui';
import { axisLabel } from '../../lib/compare';
import { closeDetail, imageMenu, rateItems, setFilters, walk } from '../gallery/actions';
import { galleryItems, useGalleryPage } from '../gallery/useGallery';
import { neighbour } from '../gallery/nav';
import { cancelTask, taskMenu } from '../preview/comfy';
import { useJobFrame } from '../preview/LivePreview';
import { onPinch } from '../../lib/pinch';
import { FullGraph } from './FullGraph';
import { setDetailZoom } from './zoomRef';
import { Found } from '../inspect/Found';

/** The checkers' verdict in a word or two, beside the closed Inspection group. */
const inspected = (d: ImageDetail) => d.inspections!.some(r => r.verdict === 'flagged') ? 'flagged' : d.inspections!.some(r => r.verdict === 'clean') ? 'clean' : 'not looked at';


import s from './DetailPanel.module.css';

type KV = KeyValue[];
const modelKv = (d: any): KV => [['family', d.family_label || '—'],
  ['model', d.model_alias || d.model || '—', d.model_alias ? d.model : ''],
  ['loras', (d.loras || []).map((l: any) => `${l.alias || l.name} (${num(l.strength)})`).join('\n') || '—',
    (d.loras || []).some((l: any) => l.alias) ? d.loras.map((l: any) => l.name).join('\n') : '']];
const samplingKv = (d: any): KV => [['seed (Z)', num(d.seed)], ['steps (S)', num(d.steps)], ['cfg', num(d.cfg)],
  ...(d.guidance != null ? [['guidance', num(d.guidance)] as KeyValue] : []), ...(d.shift != null ? [['shift', num(d.shift)] as KeyValue] : []),
  ['sampler', `${d.sampler ?? '—'} · ${d.scheduler ?? '—'}`], ['denoise', num(d.denoise)]];

/** A side panel group, open or closed as you left it. */
function Part({ id, title, aside, children }: { id: string; title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  const shut = useUi(u => u.shutDetail), set = useUi(u => u.set);
  const open = !shut.includes(id);
  return <Collapsible title={title} open={open} aside={aside}
    onToggle={() => set({ shutDetail: open ? [...shut, id] : shut.filter(x => x !== id) })}>{children}</Collapsible>;
}

const AUTO_LABELS: Record<string, string> = {
  waiting: 'waiting', passed: 'would pass', failed: 'below the minimums', queued: 'enhanced', error: 'not queued', skipped: 'skipped' };

/** What automatic enhancement decided for this image, and why; Enhance anyway when it wasn't. */
function AutoLine({ d }: { d: ImageDetail }) {
  if (!d.auto_state) return null;
  const run = async () => {
    try { const r = await ok(client.POST('/api/auto/run', { body: { image_ids: [d.id] } })); toast(r.sent ? 'Enhancement queued.' : 'This image is already enhanced.'); refresh.queue(); refresh.images(); }
    catch (e) { toastError(e); }
  };
  return <Group gap={6} mb="xs" wrap="nowrap">
    <Text size="xs" c="dimmed">Auto: <Text span size="xs" c={d.auto_state === 'failed' || d.auto_state === 'error' ? 'red.4' : undefined}>{AUTO_LABELS[d.auto_state] ?? d.auto_state}</Text>
      {d.auto_reason ? ` · ${d.auto_reason}` : ''}</Text>
    {['failed', 'passed', 'error', 'waiting'].includes(d.auto_state) && <GhostButton onClick={run}>Enhance anyway</GhostButton>}
  </Group>;
}

/** Positive and negative, each under its own small label. */
const Prompts = ({ positive, negative }: { positive: string; negative: string }) => <>
  <Text size="xs" c="dimmed" mt={8} mb={4}>Positive</Text><TextBlock maxHeight="50vh">{positive}</TextBlock>
  <Text size="xs" c="dimmed" mt={8} mb={4}>Negative</Text><TextBlock maxHeight="50vh">{negative}</TextBlock>
</>;

/** The prompt's hash (focus it in the gallery), copy, and its alias (unless an alias field follows: alias undefined). */
function HashRow({ hash, alias }: { hash: string; alias?: string | null }) {
  const show = () => {
    const nav = useGalleryPage.getState().nav;
    if (!nav.some(p => p.hash === hash)) return toast(ui().mode === 'compare' ? `This prompt has only one ${axisLabel(ui().x)}, so the Matrix has nothing to show.` : 'This prompt is hidden by the current filters.');
    focusOn({ focus: hash });
  };
  return <Group gap={6}>
    <Clickable className="hash" title="Show this prompt" onClick={show}>#{hash.slice(0, 8)}</Clickable>
    <IconButton icon="copy" iconSize={15} size="sm" label="Copy hash" onClick={() => copy(shortHash(hash), 'Hash')} />
    {alias ? <AliasText alias={alias} className="alias" /> : alias === null && <Tag>unnamed</Tag>}
  </Group>;
}



function ImageMeta({ d, card }: { d: ImageDetail; card: Card }) {
  const set = useSession(x => x.set);
  const facts = [d.made_at ? dateTime(d.made_at) : null, d.aesthetic != null ? `aesthetic ${d.aesthetic.toFixed(2)}` : null,
    d.match != null ? `match ${d.match.toFixed(1)}` : null].filter(Boolean).join(' · ');
  return <>
    {shownIn('stars', 'panel') && <StarRating value={card.stars} predicted={card.auto || 0} onRate={k => rateItems([card], k)} />}
    <Text size="xs" c="dimmed" mb="sm" title="When it was generated · aesthetic score (about 1-10) · prompt match">{facts}</Text>
    <AutoLine d={d} />
    <AttributeRows d={d} onPrompt={false} />
    <Group gap={6} mb="xs">
      <Button tone="primary" disabled={!d.has_meta} title="Double-click the image" onClick={() => set({ gen: { image: d.id } })}>New task...</Button>
      <Link href={d.file} size="sm">Full size</Link>
    </Group>
    <Part id="prompt" title="Prompt" aside={d.prompt_alias || (d.prompt_hash ? '#' + d.prompt_hash.slice(0, 8) : '')}>
      {d.prompt_hash && <KeyValues rows={[['hash', <HashRow key="h" hash={d.prompt_hash} />]]} />}
      <AttributeRows d={d} onPrompt />
      <Prompts positive={d.positive || d.parse_error || '—'} negative={d.negative || '—'} />
      {d.prompt_hash && <Group gap={6} mt="sm">
        <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: [d.prompt_hash!] })}>Filter by this prompt</Button>
        {d.prompt_alias && <Button size="compact-sm" onClick={() => setFilters({ ...ui().f, prompt: ['alias:' + d.prompt_alias] })}>Filter by “{d.prompt_alias}”</Button>}
      </Group>}
    </Part>
    {!!d.inspections?.length && <Part id="inspection" title="Inspection" aside={inspected(d)}><Found found={d.inspections} /></Part>}
    <Part id="model" title="Model" aside={d.model_alias || d.model}><KeyValues rows={modelKv(d)} /></Part>
    <Part id="sampling" title="Sampling" aside={`${num(d.steps)} steps · cfg ${num(d.cfg)}`}><KeyValues rows={samplingKv(d)} /></Part>
    <Part id="file" title="File" aside={`${d.width}×${d.height}`}>
      <KeyValues rows={[['size', `${d.width}×${d.height}, ${(d.size / 1048576).toFixed(1)} MB`], ['file', d.path],
        ['sha256', d.sha256.slice(0, 16) + '…', d.sha256]]} />
      <FullGraph image={d.id} nodes={d.graph_nodes} />
    </Part>
  </>;
}

const TASK_STATE: Record<string, string> = {
  waiting: 'Waiting in the queue', running: 'Generating', done: 'Done. The image will appear in the gallery shortly.', failed: 'Failed', cancelled: 'Cancelled' };

/** An image being made (a queued job): its settings, and what its image will get (stars, attributes) as it arrives.
 *  Once its image is here, the panel shows that image. */
function TaskMeta({ id }: { id: string }) {
  const { data: t, error, refetch } = useTask(id);
  const set = useSession(x => x.set);
  const [mine, setMine] = useState<number | null>(null);  // stars just given, until the job says so too
  useEffect(() => {  // its image arrived: the panel follows it
    if (t?.image_id != null && session().detail?.kind === 'task' && session().detail?.id === id) set({ detail: { kind: 'image', id: t.image_id }, current: t.image_id });
  }, [t?.image_id, id, set]);
  if (error) return <Text c="red">{String((error as Error).message)}</Text>;
  if (!t) return <Text c="dimmed">Loading…</Text>;
  const stars = mine ?? t.stars ?? 0;
  const rate = async (k: number) => {
    const next = k === stars ? 0 : k;
    setMine(next);
    try { await ok(client.POST('/api/queue/rate', { body: { ids: [id], stars: next } })); await refetch(); } catch (e) { toastError(e); }
    setMine(null);
  };
  return <>
    {shownIn('stars', 'panel') && <StarRating value={stars} predicted={0} onRate={k => void rate(k)} />}
    <Text size="sm" mb="xs">{TASK_STATE[t.state ?? ''] ?? 'In ComfyUI'} <Text span size="xs" c="dimmed">· job {id.slice(0, 8)}</Text></Text>
    <JobAttributeRows id={id} />
    <Group gap={6} mb="xs" mt="xs"><Button tone="primary" onClick={() => set({ gen: { task: id } })}>New task...</Button>
      {(t.state === 'running' || t.state === 'waiting') && <Button tone="danger" onClick={() => cancelTask(id)}>Cancel job</Button>}</Group>
    <Part id="prompt" title="Prompt">
      {t.prompt_hash && <KeyValues rows={[['hash', <HashRow key="h" hash={t.prompt_hash} alias={t.prompt_alias ?? null} />]]} />}
      <Prompts positive={t.positive ?? ''} negative={t.negative || '—'} />
    </Part>
    <Part id="model" title="Model"><KeyValues rows={modelKv(t)} /></Part>
    <Part id="sampling" title="Sampling"><KeyValues rows={[...samplingKv(t), ['size', t.size || '—']]} /></Part>
    <FullGraph job={id} />
  </>;
}

/** The images on either side of this one, fetched ahead, so a swipe to them has no wait. */
function useNeighboursLoaded(id: number | null) {
  useEffect(() => {
    if (id == null) return;
    const items = galleryItems(), at = items.findIndex(x => x.id === id);
    for (const dir of ['left', 'right'] as const) { const j = at < 0 ? -1 : neighbour(at, dir), it = j !== at ? items[j] : null; if (it) new Image().src = light(it.file); }
  }, [id]);
}

export function DetailPanel() {
  const target = useSession(x => x.detail), set = useSession(x => x.set);
  const dw = useUi(u => u.dw), mw = useUi(u => u.mw), dh = useUi(u => u.dh), setUi = useUi(u => u.set), phone = usePhone();
  const imageId = target?.kind === 'image' ? target.id : null;
  const { data: d } = useImage(imageId);
  const items = useGalleryPage(p => p.items);
  const frame = useJobFrame(target?.kind === 'task' ? target.id : null);
  const panel = useRef<HTMLDivElement>(null);
  const zoom = useRef<import('./zoomRef').ZoomApi>(null);
  // a phone: the picture alone (no buttons, no details) after a double tap on it or a pinch in at its natural size;
  // a double tap brings them back. For looking through the images, swiping, with nothing over them
  const [bare, setBare] = useState(false);
  useEffect(() => { if (!target) setBare(false); }, [target]);
  useEffect(() => {
    const el = panel.current; if (!el || !phone) return;
    return onPinch(el, { in: () => { if ((zoom.current?.scale() ?? 1) <= 1) setBare(true); } });
  }, [phone, target]);
  useEffect(() => { setDetailZoom(target ? zoom.current : null); return () => setDetailZoom(null); }, [target, d]);
  // the live preview sits left of the panel while it is open, so it never covers its buttons
  useEffect(() => {
    const el = panel.current;
    const dock = () => document.documentElement.style.setProperty('--dright', target && el && !isPhone() ? el.offsetWidth + 'px' : '0px');
    dock();
    if (!el) return;
    const ro = new ResizeObserver(dock); ro.observe(el);
    return () => { ro.disconnect(); document.documentElement.style.setProperty('--dright', '0px'); };
  }, [target]);
  useNeighboursLoaded(phone ? imageId : null);
  if (!target) return null;
  const card = d && (items.find(x => x.id === d.id) || d);
  const width = Math.min(dw, innerWidth), metaW = clamp(mw, 240, width - 240);
  // the picture is the card's, at once (its details may still be on their way); its neighbours, for a swipe (a phone)
  const shown = imageId != null ? galleryItems() : [], at = shown.findIndex(x => x.id === imageId), here = shown[at];
  const file = target.kind === 'task' ? null : here ? here.file : d ? d.file : null;
  const trashed = target.kind === 'image' && !!(here ? here.trashed : d?.trashed);  // greyed, as on its card; in colour under the pointer
  const src = target.kind === 'task' ? frame : file && phone ? light(file) : file;  // a phone: a screen-sized picture, the file itself once zoomed in
  const side = (dir: 'left' | 'right') => { const j = at < 0 ? -1 : neighbour(at, dir), it = j !== at ? shown[j] : null; return it ? { src: light(it.file), thumb: it.thumb } : null; };
  const beside = phone && here ? { left: side('left'), right: side('right') } : undefined;
  if (target.kind === 'task' && !src) return (  // a job with no picture yet: what is known of it, and no empty box beside it
    <aside ref={panel} className={s.panel} aria-label="Image details" data-plain
      style={phone ? { gridTemplateRows: 'minmax(0, 1fr)' } : { width: metaW, gridTemplateColumns: 'minmax(0, 1fr)' }}
      onContextMenu={e => { e.preventDefault(); taskMenu(target.id, e.clientX, e.clientY, true); }}>
      <div className={s.meta}>
        <Group justify="flex-end" mb={8}><Button size="sm" onClick={closeDetail} title="Close (Esc)">Close</Button></Group>
        <TaskMeta id={target.id} />
      </div>
    </aside>
  );
  return (
    <aside ref={panel} className={s.panel} aria-label="Image details" data-bare={phone && bare ? true : undefined}
      style={phone ? { gridTemplateRows: bare ? '100dvh 0 0' : `${dh}dvh auto minmax(0, 1fr)` } : { width, gridTemplateColumns: `minmax(0,1fr) 6px ${metaW}px` }}>
      <Resizer className={s.edge} label="Resize panel" get={() => panel.current?.offsetWidth || dw} set={w => setUi({ dw: clamp(w, 560, innerWidth) })} reset={980} sign={-1} />
      <Zoomable ref={zoom} src={src} full={phone ? file : undefined} className={s.img} data-trashed={trashed || undefined} imgStyle={{ maxHeight: phone ? `${dh}dvh` : '100vh' }}
        onSwipe={target.kind === 'image' ? to => walk(to === 'left' ? 'right' : 'left', false) : undefined}  // swept away to the left: the next one
        beside={beside} placeholder={phone && here ? here.thumb : undefined} bare={phone && bare}
        onDoubleClick={e => {
          if ((e.target as Element).closest('[data-nozoom]')) return;
          if (phone) setBare(b => !b);  // a phone: the picture alone, or with its buttons and details again
          else set({ gen: target.kind === 'task' ? { task: target.id } : { image: target.id } });
        }}
        onContextMenu={e => {  // the same menu as its card, for this image alone; a running task's own
          if (target.kind === 'task') { e.preventDefault(); return taskMenu(target.id, e.clientX, e.clientY, true); }
          const it = imageId != null ? galleryItems().find(x => x.id === imageId) || d : null;
          if (it) { e.preventDefault(); imageMenu(it, [it], e.clientX, e.clientY); }
        }}>
        {!(phone && bare) && <Group gap={6} className={s.nav} data-nozoom>
          {target.kind === 'image' && <>
            <IconButton icon="prev" tone="default" size={34} label="Previous" keys="←" onClick={() => walk('left', false)} />
            <IconButton icon="next" tone="default" size={34} label="Next" keys="→" onClick={() => walk('right', false)} />
          </>}
          <Button size="sm" onClick={closeDetail} title="Close (Esc)">Close</Button>
        </Group>}
      </Zoomable>
      {phone ? <Resizer axis="y" label="Resize details" get={() => innerHeight * dh / 100} set={h => setUi({ dh: clamp(h / innerHeight * 100, 20, 80) })} reset={innerHeight / 2} sign={1} />
        : <Resizer label="Resize details" get={() => metaW} set={w => setUi({ mw: clamp(w, 240, width - 240) })} reset={340} sign={-1} />}
      <div className={s.meta}>{target.kind === 'task' ? <TaskMeta id={target.id} /> : d && card ? <ImageMeta d={d} card={card} /> : <Text c="dimmed">Loading…</Text>}</div>
    </aside>
  );
}
