// The gallery's toolbar: mode, group by / compare axes, the prompt navigator, the count, pages, sort, size.
import { ActiveLabels } from '../labels/ActiveLabels';
import { SimilarChip } from '../similar/SimilarChip';
import { SORT as BY_LIKENESS, setOrder, useSimilar } from '../similar/similar';
import { useEffect, useMemo } from 'react';
import { Group, Text } from '../../ui';
import type { NavPrompt } from '../../api/types';
import { MAX_AXES, axes as fields, axisLabel } from '../../lib/compare';
import { count as short, exact, shortHash } from '../../lib/format';
import { type Attribute, attributesRead, narrowing, useAttributes } from '../attributes/api';
import { layersOf } from '../../lib/stack';
import { focusOn, setAxes, ui, useParam, useUi } from '../../store/ui';
import { Button, Dropdown, GhostButton, Icon, IconButton, OrderedPicker, Pager as PagerUi, Segmented, Slider, SortControl, Tip, ToolbarField, copy, showMenuAt, showMenuOnceRead, usePhone } from '../../ui';
import { useSession } from '../../store/session';
import { useGalleryPage, CUSTOM } from './useGallery';
import { setFilters } from './actions';
import { SelectMode } from '../shell/SelectMode';
import { AddFiles } from '../adding/AddFiles';
import { shownFor, useShownWord } from './shown';
import s from './Toolbar.module.css';


/** Up to MAX_AXES fields, in order (the first sorts first). */
function AxisPicker({ isX }: { isX: boolean }) {
  const x = useUi(u => u.x), y = useUi(u => u.y);
  const cur = isX ? x : y, options = isX ? fields() : fields().filter(([v]) => !x.includes(v));
  const toggle = (v: string) => {
    const k = cur.indexOf(v);
    let next = cur;
    if (k >= 0) { if (cur.length > 1 || !isX) next = cur.filter(a => a !== v); else return; }
    else if (cur.length < MAX_AXES) next = [...cur, v];
    else return;
    if (isX) setAxes(next, y.filter(f => !next.includes(f))); else setAxes(x, next);
  };
  return <OrderedPicker options={options} value={cur} onToggle={toggle} label={cur.length ? axisLabel(cur) : 'none'}
    tip={isX ? 'Fields for the rows' : 'Fields for the columns'} note={isX ? `1 to ${MAX_AXES} fields` : `Up to ${MAX_AXES} fields`} />;
}

/** Z: the fields that vary a picture; their images stack into one card. Not a compare axis. Two at most: a stack
 * unfolds onto a grid, the first field across and the second down. */
const MAX_Z = 2;
function ZPicker() {
  const z = useUi(u => u.z), x = useUi(u => u.x), y = useUi(u => u.y), mode = useUi(u => u.mode), phone = usePhone();
  const taken = mode === 'compare' ? [...x, ...y] : [];
  const toggle = (v: string) => {
    const next = z.includes(v) ? z.filter(a => a !== v) : z.length < MAX_Z ? [...z, v] : z;
    setAxes(x, y, next);  // kept with the prompt's axes in Compare
  };
  return <OrderedPicker options={fields().filter(([v]) => !taken.includes(v))} value={z} onToggle={toggle} label={z.length ? axisLabel(z) : phone ? 'Stack by' : 'none'}
    tip="Stack variations" note={`Up to ${MAX_Z} fields`} />;
}

/** The layer shown: one Z value of every stack, stepped through (PageUp / PageDown); none: the stacks as they are. */
function LayerBar() {
  const z = useUi(u => u.z), layer = useUi(u => u.layer), set = useUi(u => u.set);
  const items = useGalleryPage(p => p.items);
  const layers = useMemo(() => layersOf(items, z), [items, z]);
  if (!z.length || layers.length < 2) return null;
  const k = layer ? layers.indexOf(layer) : -1;
  return <ToolbarField label="Layer" title="Show one layer">
    <IconButton icon="‹" label="Layer below" command="gallery.layer_down" disabled={k === 0} onClick={() => set({ layer: k < 0 ? layers[layers.length - 1] : layers[k - 1] })} />
    <Tip label="Show all layers"><Button size="compact-xs" tone="quiet" aria-label={`Layer ${k < 0 ? 'all' : layer}: show all`} onClick={() => set({ layer: null })}>{k < 0 ? 'all' : layer}</Button></Tip>
    <IconButton icon="›" label="Layer above" command="gallery.layer_up" disabled={k === layers.length - 1} onClick={() => set({ layer: layers[k + 1] })} />
    <small className="muted">{k < 0 ? layers.length : `${k + 1}/${layers.length}`}</small>
  </ToolbarField>;
}

/** ‹ abcd1234 (4/18) ›: steps through the exact prompts in the filters ("All" first; wraps around). */
function PromptNav({ nav, focus }: { nav: NavPrompt[]; focus: string | null }) {
  const cmp = useUi(u => u.mode === 'compare'), x = useUi(u => u.x), shown = useShownWord();
  const stops = ['', ...nav.map(p => p.hash)], p = nav.find(q => q.hash === focus);
  const step = (d: number) => { const i = Math.max(0, stops.indexOf(focus || '')); go(stops[(i + d + stops.length) % stops.length] ?? ''); };
  const go = (h: string) => { focusOn({ focus: h }); document.querySelector('[data-scroll]')?.scrollTo({ top: 0 }); };
  const tip = p ? `${p.alias ? p.alias + ' · ' : ''}${short(p.count)} ${shown}${cmp ? ` · ${p.span} ${axisLabel(x)}` : ''}` : 'All prompts';
  const LISTED = 300;  // a menu is for picking by eye: past this, the arrows and the search do the rest
  const near = nav.length > LISTED && p ? nav.slice(Math.max(0, Math.min(nav.indexOf(p) - LISTED / 2, nav.length - LISTED))).slice(0, LISTED) : nav.slice(0, LISTED);
  const list = (el: Element) => showMenuAt(el, [{ label: `All (${nav.length})`, on: !focus, run: () => go('') },
    ...(nav.length > LISTED ? [{ h: `${LISTED} of ${nav.length} listed` }] : []),
    ...near.map(q => ({ label: `${q.hash.slice(0, 8)}${q.alias ? ' · ' + q.alias : ''} · ${q.count}${cmp ? ` · ${q.span} ${axisLabel(x)}` : ''}`, on: q.hash === focus, run: () => go(q.hash) }))]);
  return (
    <Group gap={4} wrap="nowrap">
      <PagerUi what="prompt" canPrev={stops.length > 1} canNext={stops.length > 1} onPrev={() => step(-1)} onNext={() => step(1)}
        label={<Tip label={tip}><Button size="compact-sm" className={s.cur} onClick={e => list(e.currentTarget)}>
          {p ? <>{p.hash.slice(0, 8)} <small>({nav.indexOf(p) + 1}/{nav.length})</small></> : <>All <small>({nav.length})</small></>}
        </Button></Tip>} />
      {p && <>
        <IconButton icon="all" label="All prompts" onClick={() => go('')} />
        <IconButton icon="copy" label="Copy hash" onClick={() => copy(shortHash(p.hash), 'Hash')} />
        <GhostButton onClick={() => setFilters({ ...ui().f, prompt: [p.hash] })}>Filter by this prompt</GhostButton>
      </>}
    </Group>
  );
}

/** The next or previous page (Ctrl+← / →, the floating pager); the view back at the top. */
export function turnPage(d: number) {
  const { page, pages } = useGalleryPage.getState();
  const to = Math.max(0, Math.min(pages - 1, page + d));
  if (to === page) return;
  useGalleryPage.setState({ page: to });
  document.querySelector('[data-scroll]')?.scrollTo({ top: 0 });
}

/** rows: pages of whole rows, so of no fixed size: no range of images. */
export function Pager({ size, rows }: { size: number; rows?: boolean }) {
  const page = useGalleryPage(p => p.page), pages = useGalleryPage(p => p.pages), n = useGalleryPage(p => p.items.length);
  if (pages < 2) return null;
  const a = page * size + 1, b = a + Math.max(0, n - 1);  // the cards on this page
  return <PagerUi label={<>page {page + 1} of {pages}{rows ? null : <> <small>({a}–{b})</small></>}</>} canPrev={!!page} canNext={page + 1 < pages} onPrev={() => turnPage(-1)} onNext={() => turnPage(1)} commands={['gallery.previous_page', 'gallery.next_page']} />;
}

/** A phone: the filters (a sheet) and Select mode (a tap picks), in place of the sidebar and Ctrl+click; the tools
 * that arrange the gallery, changed seldom, behind Arrange (how many are set, on the button). */
function PhoneTools() {
  const n = useUi(u => narrowing(u)), open = useUi(u => u.arranging), set = useUi(u => u.set);
  const arranged = useUi(u => (u.mode === 'compare' ? 1 : 0) + (u.group && u.mode !== 'compare' ? 1 : 0) + (u.z.length ? 1 : 0));
  return <>
    <Button size="compact-sm" leftSection={<Icon name="filter" size={14} />} onClick={() => useSession.getState().set({ filters: true })}>Filters{n ? ` (${n})` : ''}</Button>
    <Button size="compact-sm" aria-expanded={open} rightSection={open ? '▴' : '▾'} onClick={() => set({ arranging: !open })}>Arrange{arranged ? ` (${arranged})` : ''}</Button>
    <SelectMode hint="A tap picks a card" onLeave={() => useSession.getState().set({ picked: new Set() })} />
    <span className={s.sp} />
    <IconButton icon="fullscreen" label="Full screen" tip={false} onClick={() => useSession.getState().set({ clean: true })} />
  </>;
}

/** A phone's card size: how many cards across (two by default). */
const ACROSS = [1, 6];
function Across() {
  const n = useUi(u => u.across), set = useUi(u => u.set);
  return <Group gap={2} wrap="nowrap">
    <IconButton icon="minus" label="Smaller cards" tip={false} disabled={n >= ACROSS[1]} onClick={() => set({ across: n + 1 })} />
    <IconButton icon="plus" label="Larger cards" tip={false} disabled={n <= ACROSS[0]} onClick={() => set({ across: n - 1 })} />
  </Group>;
}

export function Toolbar({ nav, focus, total, size, rows }: { nav: NavPrompt[]; focus: string | null; total: number; size: number; rows?: boolean }) {
  const mode = useUi(u => u.mode), group = useUi(u => u.group), sort = useUi(u => u.sort), desc = useUi(u => u.desc), thumb = useUi(u => u.thumb), set = useUi(u => u.set);
  const phone = usePhone(), arranging = useUi(u => u.arranging), kind = useParam('kind', 'images');
  const groupBy = <Dropdown size="xs" w={phone ? 104 : 120} aria-label="Group by" value={group} onChange={v => set({ group: v })}
    data={[{ value: '', label: phone ? 'Group by' : 'none' }, ...fields().map(([value, label]) => ({ value, label }))]} />;
  // the Sort list, as the attributes say: each one's place, and the heading some stand under (a submenu, A-Z)
  const attrs = useAttributes();  // undefined until read (the server restarting after an update): no order is judged meanwhile
  const sortsOf = (all: Attribute[]) => all.filter(a => a.sorts).sort((a, b) => a.show.sort! - b.show.sort! || a.label.localeCompare(b.label));
  const sortable = sortsOf(attrs ?? []);
  // "Similar" is open: the order is that view's own (by closeness, the first in the list, or another picked there);
  // the gallery's own order is left as it was
  const like = useSimilar();
  const order = like ? { sort: like.sort, desc: like.desc } : { sort, desc }, setSort = like ? setOrder : set;
  const likeness = like ? [{ value: BY_LIKENESS, label: 'Similarity' }] : [];
  // in rows (Matrix, or grouped): Custom, the order the user drags the rows (and the Matrix's columns) into
  const custom = !like && (mode === 'compare' || !!group) ? [{ value: CUSTOM, label: 'Custom' }] : [];
  const sorts = [...likeness, ...custom, ...sortable.map(a => ({ value: a.key, label: a.label }))];
  const sortNow = !attrs || sorts.some(o => o.value === order.sort) ? order.sort : 'made';
  // a criterion no longer offered: the list is sorted by what the control says. Only once the attributes are read:
  // before, every saved order would look gone, and the user's own was lost at each restart
  useEffect(() => { if (attrs && sortNow !== order.sort) setSort({ sort: sortNow }); }, [attrs, sortNow, order.sort, setSort]);
  const sortMenu = (under: Element) => {
    if (attrs) showMenuAt(under, sortEntries(sortable)); else showMenuOnceRead(under, attributesRead().then(all => sortEntries(sortsOf(all))));
  };
  const sortEntries = (sortable: Attribute[]) => {
    const pick = (a: typeof sortable[number]) => ({ label: a.label, on: a.key === sortNow, run: () => setSort({ sort: a.key }) });
    const headings = [...new Set(sortable.map(a => a.show.sort_group).filter((g): g is string => !!g))];
    return [...[...likeness, ...custom].map(o => ({ label: o.label, on: o.value === sortNow, run: () => setSort({ sort: o.value, desc: true }) })), ...sortable.filter(a => !a.show.sort_group).map(pick), ...headings.map(h => ({ label: h, sub: sortable.filter(a => a.show.sort_group === h).map(pick) }))];
  };
  const sortBy = <SortControl width={phone ? 96 : 120} value={sortNow} options={sorts} desc={order.desc} onPick={sortMenu} directionless={sortNow === CUSTOM}
    onChange={v => setSort({ sort: v })} onDirection={d => setSort({ desc: d })} />;
  const modeSeg = <Segmented size={phone ? 'xs' : 'sm'} value={mode} onChange={v => focusOn({ mode: v })} data={[['gallery', 'Grid'], ['compare', 'Matrix']]} />;
  const axes = mode === 'compare'
    ? <Group gap={6}><Text size="sm">Rows</Text><AxisPicker isX /><Text size="sm">Columns</Text><AxisPicker isX={false} /></Group>
    : phone ? groupBy : <ToolbarField label="Group by">{groupBy}</ToolbarField>;
  const count = <Text size="sm" c="dimmed"><b className={s.total} title={exact(total)}>{short(total)}</b> {shownFor(total, kind)}</Text>;
  if (phone) return (  // what to show; how it is arranged (when opened); its order and size; where in it
    <div className={s.phone}>
      <Group gap={6} wrap="nowrap"><PhoneTools /></Group>
      {arranging && <Group gap={6} wrap="wrap" className={s.arrange}>{modeSeg}{axes}<ZPicker /></Group>}
      <Group gap={6} wrap="wrap">{sortBy}<LayerBar /><span className={s.sp} /><Across /></Group>
      <Group gap={6} wrap="wrap">{!like && <><PromptNav nav={nav} focus={focus} /><ActiveLabels /></>}<SimilarChip /><span className={s.sp} />{count}<AddFiles /><Pager size={size} rows={rows} /></Group>
    </div>
  );
  return (
    <Group gap="md" className={s.tools} wrap="wrap">
      {modeSeg}
      {axes}
      <ToolbarField label="Stack by"><ZPicker /></ToolbarField>
      <LayerBar />
      {!like && <><PromptNav nav={nav} focus={focus} /><ActiveLabels /></>}
      <SimilarChip />
      <span className={s.sp} />
      {count}
      <AddFiles />
      <Pager size={size} rows={rows} />
      <ToolbarField label="Sort">{sortBy}</ToolbarField>
      <ToolbarField label="Size"><Slider w={110} min={120} max={420} step={20} value={thumb} onChange={v => set({ thumb: v })} thumbLabel="Card size" />  {/* the store's: Ctrl+wheel and pinch move it too */}</ToolbarField>
    </Group>
  );
}
