// The side panel: one image (its prompts and graph load only here), or the task running in ComfyUI.
import { shownIn } from '../attributes/api';
import { useEffect, useRef, useState } from 'react';
import { Group, Text, useIdle } from '../../ui';
import { client, errorText, ok } from '../../api/client';
import { refresh, useImage, useIsRunning, usePref, useTask } from '../../api/queries';
import type { Card, ImageDetail } from '../../api/types';
import { dateTime, isVideo, kindOf, light } from '../../lib/format';
import { kinds } from '../../lib/kinds';
import { session, usePanelSubject, useSession } from '../../store/session';
import { ui, useUi } from '../../store/ui';
import {
  Button, Collapsible, GhostButton, Icon, IconButton, KeyValues, Resizer, StarRating, Zoomable, clamp, isPhone, toast, usePhone, useSideways,
  toastError,
} from '../../ui';
import { InspectJobView } from '../inspect/JobView';
import { closeDetail, imageMenu, leaveFull, peek, rateItems, toggleFull, walk } from '../gallery/actions';
import { Place } from '../gallery/Place';
import { galleryItems, useGalleryPage } from '../gallery/useGallery';
import { cancelTask, taskMenu } from '../preview/comfy';
import { useFrame } from '../preview/frames';
import { onPinch } from '../../lib/pinch';
import { useBackCloses } from '../../lib/back';
import { FullGraph } from './FullGraph';
import { HashRow, Prompts } from './prompt';
import { setDetailZoom } from './zoomRef';
import { useJobArtifacts } from '../artifacts/artifacts';
import { JobArtifacts } from '../artifacts/panel';
import { sections } from '../../app/panelSections';
import { factsKv, modelKv, samplingKv, videoKv } from './facts';

import { heldForMore } from '../../lib/held';
import { useLookOnly } from '../access/AccessGate';
import s from './DetailPanel.module.css';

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
    try { const r = await ok(client.POST('/api/auto/run', { body: { image_ids: [d.id] } })); toast(r.sent ? 'Enhancement queued.' : `This ${isVideo(d.path) ? 'video' : 'image'} is already enhanced.`); refresh.queue(); refresh.images(); }
    catch (e) { toastError(e); }
  };
  return <Group gap={6} mb="xs" wrap="nowrap">
    <Text size="xs" c="dimmed">Auto: <Text span size="xs" c={d.auto_state === 'failed' || d.auto_state === 'error' ? 'red.4' : undefined}>{AUTO_LABELS[d.auto_state] ?? d.auto_state}</Text>
      {d.auto_reason ? ` · ${d.auto_reason}` : ''}</Text>
    {['failed', 'passed', 'error', 'waiting'].includes(d.auto_state) && <GhostButton onClick={run}>Enhance anyway</GhostButton>}
  </Group>;
}

/** The top row of the details: what this is on the left (its stars, or its job's state), its actions on the right,
 * in one row and one size: Cancel job (an image still being made), New task (always), Close (when there is no
 * picture, whose own bar has Close). */
function Head({ children, cancel, onNew, newOff, onClose }: {
  children: React.ReactNode; cancel?: string | null; onNew?: () => void /* none: nothing New task could open (a job that makes nothing) */; newOff?: boolean; onClose?: () => void;
}) {
  return <Group justify="space-between" align="center" gap={8} data-head>
    <div style={{ minWidth: 0 }}>{children}</div>
    <Group gap={6} wrap="nowrap" style={{ flexShrink: 0, marginLeft: 'auto' }}>
      {cancel && <Button size="compact-sm" tone="danger" onClick={() => cancelTask(cancel)}>Cancel job</Button>}
      {onNew && <Button tone="primary" size="compact-sm" px={6} disabled={newOff} aria-label="New task..." title="New task" onClick={onNew}><Icon name="plus" size={16} /></Button>}
      {onClose && <Button size="compact-sm" onClick={onClose} title="Close (Esc)">Close</Button>}
    </Group>
  </Group>;
}

/** The details still on their way (or what went wrong): with Close, where the top row would have it. */
const Waiting = ({ onClose, children = 'Loading…', error }: { onClose?: () => void; children?: React.ReactNode; error?: boolean }) =>
  <Group justify="space-between" wrap="nowrap" gap={8}>
    <Text c={error ? 'red' : 'dimmed'}>{children}</Text>
    {onClose && <Button size="compact-sm" onClick={onClose} title="Close (Esc)">Close</Button>}
  </Group>;

function ImageMeta({ d, card, onClose }: { d: ImageDetail; card: Card; onClose?: () => void }) {
  const set = useSession(x => x.set), look = useLookOnly();
  const facts = [d.made_at ? dateTime(d.made_at) : null, d.aesthetic != null ? `aesthetic ${d.aesthetic.toFixed(2)}` : null,
    d.match != null ? `match ${d.match.toFixed(1)}` : null].filter(Boolean).join(' · ');
  const stars = shownIn('stars', 'panel') ? <StarRating value={card.stars} predicted={card.auto || 0} onRate={look ? undefined : k => rateItems([card], k)} /> : null;
  // an image being made: its job's state leads the top row, and the stars have a line of their own below it
  return <>
    <Head cancel={d.making} newOff={!d.has_meta} onNew={look ? undefined : () => set({ gen: d.making ? { task: d.making } : { image: d.id } })} onClose={onClose}>
      {d.making ? <JobState job={d.making} /> : stars}
    </Head>
    {d.making && stars && <div style={{ marginTop: 6 }}>{stars}</div>}
    <Text size="xs" c="dimmed" mb="sm" title="When it was generated · aesthetic score (about 1-10) · prompt match">
      {d.making ? [facts, `job ${d.making.slice(0, 8)}`].filter(Boolean).join(' · ') : facts}
    </Text>
    {!d.making && <AutoLine d={d} />}
    {sections.use().filter(x => !x.when || x.when(d)).map(x => <Part key={x.id} id={x.id} title={x.title} aside={x.aside?.(d)}><x.View d={d} /></Part>)}
    <FullGraph image={d.id} nodes={d.graph_nodes} />
  </>;
}

// a job that has no image (it ended without one): how it ended
const TASK_STATE: Record<string, string> = { done: 'Done. No file was saved.', failed: 'Failed', cancelled: 'Cancelled' };

/** An image not generated yet: where its job is. */
function JobState({ job }: { job: string }) {
  return <Text size="sm" fw={600}>{useIsRunning(job) ? 'Generating' : 'Queued'}</Text>;
}

/** An image being made (a queued job): its settings, and what its image will get (stars, attributes) as it arrives.
 *  Once its image is here, the panel shows that image. */
// (a job that makes nothing saves no file: its states say only how far it is)
const LOOKS_STATE: Record<string, string> = { waiting: 'Waiting', running: 'Running', done: 'Done', failed: 'Failed', cancelled: 'Cancelled' };

function TaskMeta({ id, onClose }: { id: string; onClose?: () => void }) {
  const { data: t, error } = useTask(id);
  const { data: made } = useJobArtifacts(t && t.image_id == null ? id : null);  // what it is made from
  const shown = useRef<{ id: string; node: React.ReactNode } | null>(null);  // this job's details as last shown
  const set = useSession(x => x.set);
  useEffect(() => {  // a job that has an image (from the moment it is queued, in its own space): the panel shows that image
    const d = session().detail;
    if (t?.image_id == null || d?.kind !== 'task' || d.id !== id) return;
    const card = ui().tab === 'gallery' && galleryItems().some(x => x.id === t.image_id);  // among the gallery's cards: that card
    set(card ? { current: t.image_id, detail: { kind: 'current' } } : { detail: { kind: 'image', id: t.image_id } });
  }, [t?.image_id, id, set]);
  if (error) return <Waiting onClose={onClose} error>{String((error as Error).message)}</Waiting>;
  // its image's details on their way (the panel moves to the image): this job's, as last shown, stay meanwhile
  if (!t || t.image_id != null) return (shown.current?.id === id ? shown.current.node : null) ?? <Waiting onClose={onClose} />;
  // a job that makes nothing (Inspect): what it does and what it is about, in the place of a model and a prompt
  const node = !t.sampler && !t.model ? <>
    <Head onClose={onClose}>
      <Text size="sm">{t.task || 'Job'} · {LOOKS_STATE[t.state ?? ''] ?? 'In ComfyUI'} <Text span size="xs" c="dimmed">· job {id.slice(0, 8)}</Text></Text>
    </Head>
    <div style={{ height: 8 }} />
    {t.inspect && <InspectJobView id={id} job={t.inspect} />}
    <FullGraph job={id} />
  </> : <>
    <Head onNew={() => set({ gen: { task: id } })} onClose={onClose}>
      <Text size="sm">{TASK_STATE[t.state ?? ''] ?? 'In ComfyUI'} <Text span size="xs" c="dimmed">· job {id.slice(0, 8)}</Text></Text>
    </Head>
    <div style={{ height: 8 }} />
    <Part id="model" title="Model"><KeyValues rows={modelKv(t)} /></Part>
    <Part id="sampling" title="Sampling"><KeyValues rows={[...samplingKv(t), ['size', t.size || '—']]} /></Part>
    {videoKv(t).length > 0 && <Part id="video" title="Video"><KeyValues rows={videoKv(t)} /></Part>}
    {factsKv(t, 'settings').length > 0 && <Part id="settings" title="Settings"><KeyValues rows={factsKv(t, 'settings')} /></Part>}
    <Part id="prompt" title="Prompt">
      {t.prompt_hash && <KeyValues rows={[['hash', <HashRow key="h" hash={t.prompt_hash} alias={t.prompt_alias ?? null} />]]} />}
      <Prompts positive={t.positive ?? ''} negative={t.negative || '—'} />
    </Part>
    {made?.length ? <Part id="artifacts" title="Artifacts" aside={<Text span size="xs" c="dimmed">{made.length}</Text>}><JobArtifacts job={id} /></Part> : null}
    <FullGraph job={id} />
  </>;
  shown.current = { id, node };
  return node;
}

/** The images on either side of this one, fetched ahead, so a swipe to them has no wait. */
function useNeighboursLoaded(id: number | null) {
  useEffect(() => {
    if (id == null) return;
    if (galleryItems().some(x => x.id === id)) for (const dir of ['left', 'right'] as const) { const it = peek(dir); if (it?.file) new Image().src = light(it.file); }
  }, [id]);
}

export function DetailPanel() {
  const target = usePanelSubject();
  useBackCloses(!!target, closeDetail);  // the browser's Back closes the panel
  const dw = useUi(u => u.dw), mw = useUi(u => u.mw), dh = useUi(u => u.dh), setUi = useUi(u => u.set), phone = usePhone(), sideways = useSideways();
  const imageId = target?.kind === 'image' ? target.id : null;
  const { data: d, error: unread } = useImage(imageId);
  const items = useGalleryPage(p => p.items);
  // an image not generated yet (a job's card, or a job opened from the Queue): its job, whose frames are its picture for now
  const job = target?.kind === 'task' ? target.id : (items.find(x => x.id === imageId) ?? d)?.making ?? null;
  const frame = useFrame(job);
  const panel = useRef<HTMLDivElement>(null);
  const zoom = useRef<import('./zoomRef').ZoomApi>(null);
  // a phone: the picture alone (no buttons, no details) after a double tap on it or a pinch in at its natural size;
  // a tap brings them back. For looking through the images, swiping, with nothing over them
  const [bare, setBare] = useState(false);
  const full = useSession(x => x.full) && !!target;  // the picture over the whole screen: the same player, buttons and keys
  const quiet = useIdle(full);  // full screen is for the picture: its buttons go after a moment with nothing done, and come back at the first move
  const viewer = { fill: usePref<boolean>('gallery.viewer.fill_screen') ?? true, autoplay: usePref<boolean>('gallery.viewer.autoplay') ?? true,
    loop: usePref<boolean>('gallery.viewer.loop') ?? true };
  useEffect(() => { if (!target) setBare(false); }, [target]);
  useBackCloses(full, leaveFull);  // Back leaves the full screen first, then closes the panel
  useEffect(() => {  // the monitor too (a setting): leaving it (Esc, the browser's own way out) leaves the full screen
    if (!full || !viewer.fill) return;
    let entered = false;  // a way out counts once this one is in (the last one's, still under way, doesn't)
    const changed = () => { if (document.fullscreenElement) entered = true; else if (entered && session().full) leaveFull(); };
    document.addEventListener('fullscreenchange', changed);
    void document.documentElement.requestFullscreen?.().catch(() => {});
    return () => { document.removeEventListener('fullscreenchange', changed); if (document.fullscreenElement) void document.exitFullscreen().catch(() => {}); };
  }, [full, viewer.fill]);
  useEffect(() => {
    const el = panel.current; if (!el || !phone) return;
    return onPinch(el, { in: () => { if ((zoom.current?.scale() ?? 1) <= 1) setBare(true); } });
  }, [phone, target]);
  useEffect(() => { setDetailZoom(target ? zoom : null); return () => setDetailZoom(null); }, [target]);
  kinds.use();  // (an extension's kinds, with their views, come while the page is open)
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
  const lastMeta = useRef<{ id: number | null; node: React.ReactNode } | null>(null);
  if (!target) { lastMeta.current = null; return null; }
  const card = d && (items.find(x => x.id === d.id) || d);
  const width = Math.min(dw, innerWidth), metaW = clamp(mw, 240, width - 240);
  // the picture is the card's, at once (its details may still be on their way); its neighbours, for a swipe (a phone)
  const shown = imageId != null ? galleryItems() : [], at = shown.findIndex(x => x.id === imageId), here = shown[at];
  const file = job ? null : here ? here.file : d ? d.file : null;
  const trashed = target.kind === 'image' && !!(here ? here.trashed : d?.trashed);  // greyed, as on its card; in colour under the pointer
  const video = !job && isVideo(here?.path ?? d?.path);
  const Own = job ? undefined : kindOf(here?.path ?? d?.path).View;  // a kind that shows its files itself (an extension's: a 3D model)
  const src = job ? frame : file && phone && !video ? light(file) : file;  // a phone: a screen-sized picture, the file itself once zoomed in
  const side = (dir: 'left' | 'right') => { const it = at < 0 ? null : peek(dir); return it?.file ? { src: light(it.file), thumb: it.thumb } : null; };  // where a swipe leads (through a stack's images too)
  // what a right click on the picture shows (More actions, too): the same menu as its card, for this image alone; a running task's own
  const menu = (x: number, y: number, more = false) => {
    if (job) { taskMenu(job, x, y, true); return true; }
    const it = imageId != null ? galleryItems().find(c => c.id === imageId) || d : null;
    if (it) imageMenu(it, [it], x, y, more);
    return !!it;
  };
  const beside = phone && here ? { left: side('left'), right: side('right') } : undefined;
  const plain = !!job && !src;  // no picture yet: no picture bar either, so Close is in the details' top row
  const close = plain ? closeDetail : undefined;
  // the details as last shown stay while the next ones are read (a job that starts and gets its card, its image arriving,
  // the next image): the text never goes blank and back
  const kept = lastMeta.current?.id === imageId ? lastMeta.current.node : null;  // this image's, as last shown
  // the details could not be read (the file gone, the server refusing): why, in the place of a Loading that never ends
  const failed = unread && d?.id !== imageId ? <Waiting onClose={close} error>{errorText(unread)}</Waiting> : null;
  const meta = target.kind === 'task' ? <TaskMeta id={target.id} onClose={close} /> : d && card && d.id === imageId ? <ImageMeta d={d} card={card} onClose={close} />
    : failed ?? (d && card ? <ImageMeta d={d} card={card} onClose={close} /> : kept ?? <Waiting onClose={close} />);
  if (target.kind !== 'task' && d && card && d.id === imageId) lastMeta.current = { id: imageId, node: meta };
  if (plain) return (  // no picture yet: what is known of it, and no empty box beside it
    <aside ref={panel} className={s.panel} aria-label="Details" data-plain
      style={phone ? { gridTemplateRows: 'minmax(0, 1fr)' } : { width: metaW, gridTemplateColumns: 'minmax(0, 1fr)' }}
      onContextMenu={e => { e.preventDefault(); taskMenu(job, e.clientX, e.clientY, true); }}>
      <div className={s.meta}>{meta}</div>
    </aside>
  );
  return (
    <aside ref={panel} className={s.panel} aria-label="Details" data-bare={phone && bare ? true : undefined} data-full={full || undefined}
      style={phone ? bare ? { gridTemplateRows: '100dvh 0 0' }
        : sideways ? { gridTemplate: 'minmax(0, 1fr) / minmax(0, 3fr) minmax(220px, 2fr)' }  // the picture beside its details
          : { gridTemplateRows: `min(${dh}dvh + 80px, 100dvh - 90px) auto minmax(0, 1fr)` }  // (80: the rows of buttons over and under the picture)
        : { width, gridTemplateColumns: `minmax(0,1fr) 6px ${metaW}px` }}>
      <Resizer className={s.edge} label="Resize panel" get={() => panel.current?.offsetWidth || dw} set={w => setUi({ dw: clamp(w, 560, innerWidth) })} reset={980} sign={-1} />
      <Zoomable ref={zoom} data-viewer src={src} video={video} own={Own && file ? <Own file={file} thumb={here?.thumb ?? d?.thumb ?? ''} alt={(here?.path ?? d?.path ?? '').split('/').pop() ?? ''} full={full} /> : undefined} play={viewer} full={phone && !video ? file : undefined} className={s.img} data-trashed={trashed || undefined} imgStyle={phone ? undefined : { maxHeight: '100dvh' }} docked={phone}
        onSingleClick={phone && (bare || (full && !video)) ? () => setBare(b => !b) : undefined}  // a tap: the buttons back; in full screen, away again too
        onSwipe={target.kind === 'image' ? to => walk(to === 'left' ? 'right' : 'left', false) : undefined}  // swept away to the left: the next one
        onSwipeUpDown={target.kind === 'image' ? to => walk(to === 'up' ? 'down' : 'up', false) : undefined}  // swept up: the one below, as the arrows
        beside={beside} placeholder={phone && here ? here.thumb : undefined} bare={phone && bare} idle={quiet}
        tools={file && <>
          <IconButton icon="fullscreen" iconSize={15} size="sm" label={full ? 'Exit full screen' : 'Full screen'} command="panel.full" onClick={toggleFull} />
          <IconButton icon="external" iconSize={15} size="sm" label="Open in a new tab" href={file} />
        </>}
        onDoubleClick={e => {
          if ((e.target as Element).closest('[data-nozoom]')) return;
          if (phone) setBare(b => !b);  // a phone: the picture alone, or with its buttons and details again
          else toggleFull();  // over the whole screen, and back (to the gallery, when it was opened from there)
        }}
        onContextMenu={e => { if (menu(e.clientX, e.clientY, heldForMore(e))) e.preventDefault(); }}>
        {!(phone && bare) && <Group gap={6} className={s.nav} data-nozoom>
          {target.kind === 'image' && <>
            <IconButton icon="prev" tone="default" size={34} label="Previous" command="gallery.left" onClick={() => walk('left', false)} />
            <IconButton icon="next" tone="default" size={34} label="Next" command="gallery.right" onClick={() => walk('right', false)} />
            <Place id={imageId} />
          </>}
          <IconButton icon="more" tone="default" size={34} label="More actions" onClick={e => { const r = e.currentTarget.getBoundingClientRect(); menu(r.left, r.bottom + 4); }} />
          {full ? <Button size="sm" onClick={toggleFull} title="Exit full screen (Esc)" aria-label="Exit full screen">{phone ? 'Exit' : 'Exit full screen'}</Button>
            : <Button size="sm" onClick={closeDetail} title="Close (Esc)">Close</Button>}
        </Group>}
      </Zoomable>
      {phone ? !sideways && <Resizer axis="y" label="Resize details" get={() => innerHeight * dh / 100} set={h => setUi({ dh: clamp(h / innerHeight * 100, 20, 80) })} reset={innerHeight / 2} sign={1} />
        : <Resizer label="Resize details" get={() => metaW} set={w => setUi({ mw: clamp(w, 240, width - 240) })} reset={340} sign={-1} />}
      <div className={s.meta}>{meta}</div>
    </aside>
  );
}
