// The gallery's toolbar: mode, group by / compare axes, the prompt navigator, the count, pages, sort, size.
import { useState } from 'react';
import { ActionIcon, Button, Group, Popover, SegmentedControl, Select, Slider, Text, Tooltip, UnstyledButton } from '@mantine/core';
import type { NavPrompt } from '../../api/types';
import { AXES, MAX_AXES, axisLabel } from '../../lib/compare';
import { focusOn, setAxes, ui, useUi } from '../../store/ui';
import { showMenuAt } from '../../components/ContextMenu';
import { GhostButton } from '../../components/GhostButton';
import { Icon } from '../../components/Icon';
import { copy } from '../../components/notify';
import { useGalleryPage } from './useGallery';
import { setFilters } from './actions';
import s from './Toolbar.module.css';

export const SORTS = [['new', 'newest'], ['stars', 'stars'], ['old', 'oldest'], ['seed', 'seed'], ['cfg', 'CFG'], ['steps', 'steps']];

/** Up to MAX_AXES fields, in order (the first sorts first); stays open while picking. */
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
  return (
    <Popover position="bottom-start" shadow="xl">
      <Popover.Target>
        <Tooltip label={`Up to ${MAX_AXES} fields: every combination`}>
          <Button size="compact-sm" className={s.axis} rightSection="▾">{cur.length ? axisLabel(cur) : 'none'}</Button>
        </Tooltip>
      </Popover.Target>
      <Popover.Dropdown p={4}>
        {options.map(([v, label]) => {
          const k = cur.indexOf(v);
          return <UnstyledButton key={v} className={s.pick} data-on={k >= 0 || undefined} role="menuitemcheckbox" aria-checked={k >= 0} onClick={() => toggle(v)}>
            {k >= 0 ? `${k + 1} · ` : ''}{label}</UnstyledButton>;
        })}
        <Text size="xs" c="dimmed" px={8} py={4}>Up to {MAX_AXES}; {isX ? 'at least one' : 'none'}</Text>
      </Popover.Dropdown>
    </Popover>
  );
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
      <ActionIcon variant="default" size={30} disabled={stops.length < 2} aria-label="Previous prompt" onClick={() => step(-1)}><Icon name="prev" /></ActionIcon>
      <Tooltip label={tip}><Button size="compact-sm" className={s.cur} onClick={e => list(e.currentTarget)}>
        {p ? <>{p.hash.slice(0, 8)} <small>({nav.indexOf(p) + 1}/{nav.length})</small></> : <>All <small>({nav.length})</small></>}
      </Button></Tooltip>
      <ActionIcon variant="default" size={30} disabled={stops.length < 2} aria-label="Next prompt" onClick={() => step(1)}><Icon name="next" /></ActionIcon>
      {p && <>
        <Tooltip label="All prompts"><ActionIcon variant="subtle" color="gray" aria-label="All prompts" onClick={() => go('')}><Icon name="all" /></ActionIcon></Tooltip>
        <Tooltip label="Copy hash"><ActionIcon variant="subtle" color="gray" aria-label="Copy hash" onClick={() => copy(p.hash, 'Hash')}><Icon name="copy" /></ActionIcon></Tooltip>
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
  return <Group gap={6} c="dimmed" wrap="nowrap">
    <ActionIcon variant="default" size={30} disabled={!page} aria-label="Previous page" onClick={() => go(-1)}><Icon name="prev" /></ActionIcon>
    page {page + 1} of {pages} <small>({a}–{b})</small>
    <ActionIcon variant="default" size={30} disabled={page + 1 >= pages} aria-label="Next page" onClick={() => go(1)}><Icon name="next" /></ActionIcon>
  </Group>;
}

export function Toolbar({ nav, focus, total, size }: { nav: NavPrompt[]; focus: string | null; total: number; size: number }) {
  const mode = useUi(u => u.mode), group = useUi(u => u.group), sort = useUi(u => u.sort), thumb = useUi(u => u.thumb), set = useUi(u => u.set);
  const [t, setT] = useState(thumb);
  return (
    <Group gap="md" className={s.tools} wrap="wrap">
      <SegmentedControl size="sm" value={mode} onChange={v => focusOn({ mode: v as typeof mode })} data={[{ value: 'gallery', label: 'Gallery' }, { value: 'compare', label: 'Compare' }]} />
      {mode === 'compare'
        ? <Group gap={6}><Text size="sm">Compare</Text><AxisPicker isX /><Text size="sm">across</Text><AxisPicker isX={false} /></Group>
        : <Group gap={6}><Text size="sm">Group by</Text><Select size="xs" w={120} value={group} onChange={v => set({ group: v || '' })} allowDeselect={false}
            data={[{ value: '', label: 'none' }, ...AXES.map(([value, label]) => ({ value, label }))]} /></Group>}
      <PromptNav nav={nav} focus={focus} />
      <span className={s.sp} />
      <Text size="sm" c="dimmed"><b className={s.total}>{total}</b> images</Text>
      <Pager total={total} size={size} />
      <Group gap={6}><Text size="sm" c="dimmed">Sort</Text><Select size="xs" w={100} value={sort} onChange={v => set({ sort: v || 'new' })} allowDeselect={false}
        data={SORTS.map(([value, label]) => ({ value, label }))} /></Group>
      <Group gap={6}><Text size="sm" c="dimmed">Size</Text>
        <Slider w={110} min={120} max={420} step={20} value={t} onChange={v => { setT(v); set({ thumb: v }); }} label={null} size="sm" /></Group>
    </Group>
  );
}
