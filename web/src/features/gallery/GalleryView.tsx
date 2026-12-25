// The gallery: toolbar, images (clicks, menus and drags handled once for every card), pages, selection bar.
import { count, isVideo } from '../../lib/format';
import { openMerge } from '../merge/store';
import { JOB_DRAG } from '../canvas/actions';
import { useFind } from '../../app/find';
import { compareWith } from '../../store/session';
import { imageEntries } from '../attributes/Edit';
import { useEffect, useRef, useState } from 'react';
import type { Card as CardT } from '../../api/types';
import { narrowing } from '../attributes/api';
import { useUi } from '../../store/ui';
import { session, useSession } from '../../store/session';
import { dragToComfy, imageUrl } from '../../lib/comfy';
import { stacks } from '../../lib/stack';
import { Body } from './Body';
import { Card } from './Card';
import { useStackZoom } from './Stack';
import { StackPanel, ZOOM } from './StackPanel';
import { Toolbar, Pager } from './Toolbar';
import { Button, Segmented, SelectionBar, dragGhost, isTouch, toast, usePhone } from '../../ui';
import { cardMenu, clickCard, closeDetail, selectCard, clickOutside, deleteImages, doubleClickCard, inTrash, keepEverything, newTask, onPicked, restoreImages, selectAll, selectEverything, setFilters, trashOnly } from './actions';
import { galleryItems, useGallery, useGalleryItems, useGalleryPage } from './useGallery';
import { Clean } from './Clean';
import { onPinch } from '../../lib/pinch';
import { useBackCloses } from '../../lib/back';
import { heldForMore } from '../../lib/held';
import { useShownWord } from './shown';
import { useLookOnly } from '../access/AccessGate';
import { ApiError, UNREACHABLE, errorText } from '../../api/client';
import { refresh } from '../../api/queries';
import { dropFiles } from '../adding/adding';
import s from './GalleryView.module.css';

const cardIndex = (e: React.SyntheticEvent) => {
  const el = (e.target as Element).closest<HTMLElement>('[data-i]');
  return el ? +el.dataset.i! : -1;
};

let tabbedAt = -1e9;  // when Tab was last pressed
window.addEventListener('keydown', e => { if (e.key === 'Tab') tabbedAt = performance.now(); }, true);

/** What a card answers to, handled once for all of them: on the gallery, and on the pinned stack's panel. */
const cardEvents = {
  onClick: (e: React.MouseEvent) => {
    const i = cardIndex(e), on = e.target as Element;
    if (i >= 0 && on.closest('[data-select]')) selectCard(i, e);  // the card's own button
    else if (i >= 0) clickCard(i, e);
    else if (!on.closest('button, a, input')) clickOutside();
  },
  onDoubleClick: (e: React.MouseEvent) => { const i = cardIndex(e); if (i >= 0 && !(e.target as Element).closest('[data-select]')) doubleClickCard(i); },
  onContextMenu: (e: React.MouseEvent) => { const i = cardIndex(e); if (i >= 0) { e.preventDefault(); cardMenu(i, e.clientX, e.clientY, heldForMore(e)); } },  // a finger held on it too (lib/press.ts)
  onDragStart: (e: React.DragEvent) => {  // a card dragged out (onto ComfyUI: its workflow) carries the full image, named as on disk
    const it = galleryItems()[cardIndex(e)]; if (!it) return;
    dragToComfy(e, imageUrl(it.id, it.path));
    if (it.making) e.dataTransfer.setData(JOB_DRAG, it.making);  // being made: our canvas opens its job, followed as it runs
    e.dataTransfer.effectAllowed = 'copy';
    dragGhost(e, { img: (e.target as Element).querySelector('img') });
  },
  onFocus: (e: React.FocusEvent) => {  // Tab onto a card: that card is the current one (a click sets it itself). Only
    const i = cardIndex(e), it = galleryItems()[i];  // Tab: focus handed back by a window or a menu that closed is not the user moving
    if (it && performance.now() - tabbedAt < 300 && (e.target as Element).matches('[data-i]:focus-visible') && useSession.getState().current !== it.id) useSession.getState().set({ current: it.id });
  },
  onMouseDown: (e: React.MouseEvent) => { if (e.shiftKey && (e.target as Element).closest('[data-i]')) e.preventDefault(); },
};

/** The pinned stack: its panel over the gallery's area (the sidebar and the side panel stay clear), the gallery
 * behind it dimmed and inert. Its cards are the gallery's for now: the same clicks, keys and menus. */
function Pinned({ view }: { view: React.RefObject<HTMLDivElement | null> }) {
  const cards = useGalleryItems(), z = useUi(u => u.z), zoom = useStackZoom();
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  const [box, setBox] = useState<DOMRect | null>(null);
  useEffect(() => {  // where the gallery is: it moves when the side panel or the sidebar change size
    const el = view.current; if (!el) return;
    const place = () => setBox(el.getBoundingClientRect());
    place();
    const ro = new ResizeObserver(place); ro.observe(el);
    window.addEventListener('resize', place);
    return () => { ro.disconnect(); window.removeEventListener('resize', place); };
  }, [view]);
  const pin = useSession(x => x.stack), all = useGalleryPage(p => p.items);
  const st = pin ? stacks(cards, z, pin.except)[0] : undefined;
  const unpin = () => useSession.getState().set({ stack: null });
  // the browser's Back folds the stack. One the arrows or a swipe opened closes together with the side panel (one Back
  // for both, as closeDetail does it the other way round); walking out of it takes its step back
  useBackCloses(true, () => { const s = useSession.getState(); if (s.stack?.passing && s.detail) closeDetail(); else unpin(); });
  // no longer a stack: one image of it is left here, or none (its images deleted or moved out, Z changed). An image
  // sent to the trash while trashed images are listed is still here, so it still counts
  const left = cards.length;
  useEffect(() => { if (all.length && left < 2) unpin(); }, [left, all.length]);
  if (!st || !box) return null;
  const draw = (it: CardT, tag?: string) => <Card key={it.id} it={it} i={cards.indexOf(it)} current={it.id === current} picked={picked.has(it.id)} tag={tag} />;
  return <>
    <div className={s.backdrop} style={{ left: box.left, top: box.top, width: box.width, height: box.height }} onClick={unpin} />
    <StackPanel st={st} z={z} zoom={zoom} pinned held={!pin!.passing} draw={draw} onPin={pin!.passing ? () => useSession.getState().set({ stack: { ...pin!, passing: false } }) : unpin} data-gallery className={s.pinned}
      style={{ left: box.left + 16, top: box.top + 16, maxWidth: box.width - 32, maxHeight: box.height - 32 }} {...cardEvents} />
  </>;
}

/** Blurred while loading, but only after a moment: fast answers don't flicker. */
function useSlow(on: boolean, ms = 120) {
  const [slow, setSlow] = useState(false);
  useEffect(() => { if (!on) { setSlow(false); return; } const t = setTimeout(() => setSlow(true), ms); return () => clearTimeout(t); }, [on, ms]);
  return slow;
}

export function GalleryView() {
  const g = useGallery();
  useFind('gallery', () => session().set({ filters: true }));  // Ctrl+F on a phone: the filters, where the search is
  const mode = useUi(u => u.mode), group = useUi(u => u.group), x = useUi(u => u.x), y = useUi(u => u.y), thumb = useUi(u => u.thumb), across = useUi(u => u.across), trash = useUi(u => trashOnly(u.p)), none = useUi(u => u.p.kept === '0' && u.p.trashed !== '1' && u.p.queued !== '1');
  const filtered = useUi(u => narrowing(u) > 0), shown = useShownWord();
  // the list could not be read: why (the server away is AccessGate's own notice, not an error of each request)
  const failed = g.error && !(g.error instanceof ApiError && (g.error.status === 0 || g.error.message === UNREACHABLE)) ? errorText(g.error) : null;
  useEffect(() => { if (failed && g.items.length) toast(`The gallery could not be read. ${failed}`); }, [failed]);  // eslint-disable-line react-hooks/exhaustive-deps
  const shift = useUi(u => u.shift), setUi = useUi(u => u.set);
  const picked = useSession(s => s.picked), pinned = useSession(s => !!s.stack);
  const slow = useSlow(g.loading), phone = usePhone(), look = useLookOnly();
  const tools = useRef<HTMLDivElement>(null), view = useRef<HTMLDivElement>(null);
  useEffect(() => {  // Ctrl+wheel over the images: their size (a native listener: React's wheel is passive, the page would zoom)
    const el = view.current;
    if (!el) return;
    const h = (e: WheelEvent) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      const d = -Math.sign(e.deltaY) * 20;
      if ((e.target as Element).closest('[data-stack-panel]')) {  // the pinned stack: its own zoom
        const z = useSession.getState().stackZoom ?? Math.round(useUi.getState().thumb * 1.3);
        useSession.getState().set({ stackZoom: Math.max(ZOOM.min, Math.min(ZOOM.max, z + d)) });
      } else useUi.getState().set({ thumb: Math.max(120, Math.min(420, useUi.getState().thumb + d)) });
    };
    el.addEventListener('wheel', h, { passive: false });
    return () => el.removeEventListener('wheel', h);
  }, []);
  useEffect(() => {  // a phone: a pinch out shows the images alone, one per screen (Clean.tsx)
    const el = view.current; if (!el || !phone) return;
    return onPinch(el, { out: () => useSession.getState().set({ clean: true }) });
  }, [phone]);
  useEffect(() => {  // the compare table's headers stick below the toolbar
    const el = tools.current; if (!el) return;
    const ro = new ResizeObserver(() => view.current?.style.setProperty('--toolbar-h', (getComputedStyle(el).position === 'sticky' ? el.offsetHeight : 0) + 'px'));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const sel = g.items.filter(x => picked.has(x.id));
  // a whole page selected and more listed: everything offered, as a mail client offers every message of a search
  const all = useSession(x => x.pickedAll), left = useSession(x => x.except);
  // everything selected: this page's cards are, whatever comes to it (another page, an image just made), but the ones taken out
  useEffect(() => { if (all) keepEverything(g.items); }, [all, left, g.items]);
  const offer = all ? { text: left.size ? `${count(Math.max(0, g.total - left.size))} of ${count(g.total)} ${shown} are selected.` : `All ${count(g.total)} ${shown} are selected.`,
    action: 'Select this page only', run: selectAll }
    : sel.length === g.items.length && g.total > g.items.length
      ? { text: `All ${sel.length} on this page are selected.`, action: `Select all ${count(g.total)}`, run: selectEverything } : null;
  const made = sel.filter(x => !x.making);  // an image being made has no file yet: what acts on files leaves it out
  const videos = made.filter(x => isVideo(x.path));
  return (
    <section ref={view} className={s.view} {...(look ? {} : dropFiles)} data-scroll data-gallery-view data-loading={g.loading || undefined} data-confirming={g.confirming || undefined} style={{ '--thumb': thumb + 'px', '--across': across } as React.CSSProperties}>
      <div className={s.bar} />
      <div ref={tools} className={s.tools}><Toolbar nav={g.navList} focus={g.focus} total={g.total} size={g.size} rows={g.rows} /></div>
      <div className={s.gal} role={g.items.length ? 'listbox' : undefined} aria-multiselectable={g.items.length ? true : undefined} aria-label="Gallery" data-gallery data-slow={slow || undefined} inert={pinned} {...cardEvents}>
        {g.items.length ? <Body items={g.items} mode={mode} group={group} x={x} y={y} />
          : !g.loading && <div className={s.empty}>{failed ? <>The gallery could not be read. {failed}<br /><br />
            <Button onClick={() => refresh.images()}>Try again</Button></> : filtered ? <>No {shown} match these filters<br /><br />
            <Button onClick={() => setFilters({}, '')}>Clear all filters</Button></> : none ? 'Kept, Queued and Trashed are all off. Turn one on under Files to see those files.' : trash ? 'The trash is empty.' : `No ${shown} yet. New ${shown === 'files' ? 'images and videos' : shown} appear here as soon as they are generated.`}</div>}
      </div>
      {pinned && <Pinned view={view} />}
      <Clean items={g.items} more={g.page + 1 < g.pages} />
      {g.pages > 1 && <div className={s.pager}><Pager size={g.size} rows={g.rows} /></div>}
      {sel.length > 0 && <SelectionBar count={all ? left.size ? count(Math.max(0, g.total - left.size)) : `All ${count(g.total)}` : sel.length} offer={offer} actions={[
        ...(!look && sel.some(x => x.has_meta || x.making) ? [{ label: 'New task...', run: onPicked(sel, c => newTask(c[0], c)) }] : []),
        ...(!all && made.length === 2 && !made.some(x => isVideo(x.path)) ? [{ label: 'Compare', run: () => compareWith(made[0], made[1]) }] : []),
        ...(!all && videos.length > 1 ? [{ label: `Merge ${videos.length} videos...`, run: () => openMerge(videos) }] : []),
        // a phone has no right click: what the image menu holds is here too (everything selected: read when used)
        ...(phone ? [...(look ? [] : all ? imageEntries(made).map(e => ({ ...e, run: onPicked(made, c => imageEntries(c.filter(x => !x.making)).find(x => x.label === e.label)?.run()) })) : imageEntries(made)),
          ...(inTrash(sel) ? [{ label: 'Restore', run: onPicked(sel, restoreImages) }, { label: 'Delete...', danger: true, run: onPicked(sel, c => deleteImages(c, true)) }]
          : [{ label: 'Move to trash...', danger: true, run: onPicked(sel, c => deleteImages(c)) },
            ...(isTouch() ? [{ label: 'Delete...', danger: true, run: onPicked(sel, c => deleteImages(c, true)) }] : [])])] : []),
        ...(sel.length < g.items.length ? [{ label: 'Select all', run: selectAll }] : []),
        { label: 'Clear selection', run: () => useSession.getState().set({ picked: new Set() }) }]}>
        {!phone && <label className={s.shift} title="What Shift+click selects">Multi-select:
          <Segmented size="xs" aria-label="Multi-select" value={shift} onChange={v => setUi({ shift: v })} data={[['block', 'Block'], ['line', 'Rows']]} /></label>}
      </SelectionBar>}
    </section>
  );
}
