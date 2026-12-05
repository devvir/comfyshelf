// The gallery's toolbar: mode, group by / compare axes, the prompt navigator, the count, pages, sort, size.
import { ActiveLabels } from '../labels/ActiveLabels';
import { useState } from 'react';
import { Group, Text } from '@mantine/core';
import type { NavPrompt } from '../../api/types';
import { AXES, MAX_AXES, axisLabel } from '../../lib/compare';
import { shortHash } from '../../lib/format';
import { focusOn, setAxes, ui, useUi } from '../../store/ui';
import { Button, Dropdown, GhostButton, IconButton, OrderedPicker, Pager as PagerUi, Segmented, Slider, Tip, ToolbarField, copy, showMenuAt } from '../../ui';
import { useGalleryPage } from './useGallery';
import { setFilters } from './actions';
import s from './Toolbar.module.css';

export const SORTS = [['new', 'newest'], ['stars', 'stars'], ['old', 'oldest'], ['seed', 'seed'], ['cfg', 'CFG'], ['steps', 'steps']];

/** Up to MAX_AXES fields, in order (the first sorts first). */
function AxisPicker({ isX }: { isX: boolean }) {
  const x = useUi(u => u.x), y = useUi(u => u.y);
  const cur = isX ? x : y, options = isX ? AXES : AXES.filter(([v]) => !x.includes(v));
  const toggle = (v: string) => {
    const k = cur.indexOf(v);
    let next = cur;
    if (k >= 0) { if (cur.length > 1 || !isX) next = cur.filter(a => a !== v); else return; }
    else if (cur.length < MAX_AXES) next = [...cur, v];
    else return;
    if (isX) setAxes(next, y.filter(f => !next.includes(f))); else setAxes(x, next);
  };
  return <OrderedPicker options={options} value={cur} onToggle={toggle} label={cur.length ? axisLabel(cur) : 'none'}
    tip={`Up to ${MAX_AXES} fields: every combination`} note={`Up to ${MAX_AXES}; ${isX ? 'at least one' : 'none'}`} />;
}

/** ‹ abcd1234 (4/18) ›: steps through the exact prompts in the filters ("All" first; wraps around). */
function PromptNav({ nav, focus }: { nav: NavPrompt[]; focus: string | null }) {
  const cmp = useUi(u => u.mode === 'compare'), x = useUi(u => u.x);
  const stops = ['', ...nav.map(p => p.hash)], p = nav.find(q => q.hash === focus);
  const step = (d: number) => { const i = Math.max(0, stops.indexOf(focus || '')); go(stops[(i + d + stops.length) % stops.length] ?? ''); };
  const go = (h: string) => { focusOn({ focus: h }); document.querySelector('[data-scroll]')?.scrollTo({ top: 0 }); };
  const tip = p ? `${p.alias ? p.alias + ' · ' : ''}${p.count} images${cmp ? ` · ${p.span} ${axisLabel(x)}` : ''}` : 'All prompts';
  const list = (el: Element) => showMenuAt(el, [{ label: `All (${nav.length})`, on: !focus, run: () => go('') },
    ...nav.map(q => ({ label: `${q.hash.slice(0, 8)}${q.alias ? ' · ' + q.alias : ''} · ${q.count}${cmp ? ` · ${q.span} ${axisLabel(x)}` : ''}`, on: q.hash === focus, run: () => go(q.hash) }))]);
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

export function Pager({ total, size }: { total: number; size: number }) {
  const page = useGalleryPage(p => p.page);
  const pages = Math.max(1, Math.ceil(total / size));
  if (pages < 2) return null;
  const a = page * size + 1, b = Math.min(total, a + size - 1);
  const go = (d: number) => { useGalleryPage.setState({ page: page + d }); document.querySelector('[data-scroll]')?.scrollTo({ top: 0 }); };
  return <PagerUi label={<>page {page + 1} of {pages} <small>({a}–{b})</small></>} canPrev={!!page} canNext={page + 1 < pages} onPrev={() => go(-1)} onNext={() => go(1)} />;
}

export function Toolbar({ nav, focus, total, size }: { nav: NavPrompt[]; focus: string | null; total: number; size: number }) {
  const mode = useUi(u => u.mode), group = useUi(u => u.group), sort = useUi(u => u.sort), thumb = useUi(u => u.thumb), set = useUi(u => u.set);
  const [t, setT] = useState(thumb);
  return (
    <Group gap="md" className={s.tools} wrap="wrap">
      <Segmented size="sm" value={mode} onChange={v => focusOn({ mode: v })} data={[['gallery', 'Gallery'], ['compare', 'Compare']]} />
      {mode === 'compare'
        ? <Group gap={6}><Text size="sm">Compare</Text><AxisPicker isX /><Text size="sm">across</Text><AxisPicker isX={false} /></Group>
        : <ToolbarField label="Group by"><Dropdown size="xs" w={120} value={group} onChange={v => set({ group: v })}
            data={[{ value: '', label: 'none' }, ...AXES.map(([value, label]) => ({ value, label }))]} /></ToolbarField>}
      <PromptNav nav={nav} focus={focus} />
      <ActiveLabels />
      <span className={s.sp} />
      <Text size="sm" c="dimmed"><b className={s.total}>{total}</b> images</Text>
      <Pager total={total} size={size} />
      <ToolbarField label="Sort"><Dropdown size="xs" w={100} value={sort} onChange={v => set({ sort: v || 'new' })}
        data={SORTS.map(([value, label]) => ({ value, label }))} /></ToolbarField>
      <ToolbarField label="Size"><Slider w={110} min={120} max={420} step={20} value={t} onChange={v => { setT(v); set({ thumb: v }); }} /></ToolbarField>
    </Group>
  );
}
