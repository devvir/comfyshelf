// The settings window (the gear): a page per part of the app (a sidebar; tabs on a phone), its settings
// under headings. A change is saved and applies at once.
import { useEffect, useState } from 'react';
import { ActionIcon, Group, Modal, NumberInput, Select, Switch, Tabs, Text, TextInput } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { errorText, put } from '../../api/client';
import { queryClient, refresh, useComfyOptions, usePrefs } from '../../api/queries';
import type { Pref, PrefLora } from '../../api/types';
import { useSession } from '../../store/session';
import { GhostButton } from '../../components/GhostButton';
import { Icon, type IconName } from '../../components/Icon';
import { shortName } from '../../lib/format';
import s from './Settings.module.css';
import { SearchSelect } from '../../components/SearchSelect';

const OWN = "Each image's own";
const COMFY = { checkpoint: 'checkpoints', sampler: 'samplers', scheduler: 'schedulers', loras: 'loras' } as const;  // kinds listing one of ComfyUI's
const PAGES: Record<string, IconName> = { ComfyUI: 'comfy', Library: 'library', Gallery: 'gallery', 'New task': 'plus', Enhance: 'enhance' };

const shown = (p: Pref, v: any): string =>
  p.kind === 'names' || p.kind === 'cuts' ? (v as unknown[]).join(', ')
  : p.kind === 'loras' ? (v as PrefLora[]).map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') || 'none'
  : p.kind === 'checkpoint' && !v ? OWN : String(v);
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const local = (p: Pref, v: any) => p.kind === 'bool' || p.kind === 'loras' ? v : shown(p, v);  // what the field edits

// what else changes on screen when a setting does
const APPLY: Record<string, () => void> = {
  sidebar_prompts: () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
  star_cuts: () => refresh.images(),
  comfy_url: () => refresh.queue(),
  scores: () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
};

/** LoRAs with a strength each: added, picked and removed in place. */
function LorasField({ v, setV, save, names, disabled }: { v: PrefLora[]; setV: (v: PrefLora[]) => void; save: (v: PrefLora[]) => void; names: string[]; disabled: boolean }) {
  const edit = (i: number, l: Partial<PrefLora>) => v.map((x, j) => j === i ? { ...x, ...l } : x);
  return <div className={s.loras}>
    {v.map((l, i) => <Group key={i} gap={6} wrap="nowrap">
      <SearchSelect style={{ flex: 1 }} value={l.name || null} placeholder="LoRA" allowDeselect={false} disabled={disabled} nothingFoundMessage="Not in ComfyUI"
        data={[...new Set([...names, ...(l.name ? [l.name] : [])])]} onChange={x => x && save(edit(i, { name: x }))} aria-label="LoRA" />
      <NumberInput w={84} disabled={disabled} value={l.strength} step={0.05} min={-5} max={5} decimalScale={2} aria-label="Strength"
        onChange={x => setV(edit(i, { strength: Number(x) }))} onBlur={() => save(v)} />
      <ActionIcon variant="subtle" color="gray" title="Remove" disabled={disabled} onClick={() => save(v.filter((_, j) => j !== i))}><Icon name="close" size={16} /></ActionIcon>
    </Group>)}
    <GhostButton leftSection={<Icon name="plus" size={14} />} disabled={disabled} onClick={() => setV([...v, { name: '', strength: 1 }])} style={{ alignSelf: 'flex-start' }}>Add LoRA</GhostButton>
  </div>;
}

function Row({ p, off }: { p: Pref; off: boolean }) {
  const [v, setV] = useState<any>(local(p, p.value));
  const [state, setState] = useState<{ ok?: boolean; error?: string }>({});
  useEffect(() => { setV(local(p, p.value)); }, [p.value]);  // eslint-disable-line react-hooks/exhaustive-deps
  const comfy = useComfyOptions(p.kind in COMFY).data;
  const listed = (p.kind in COMFY && comfy?.[COMFY[p.kind as keyof typeof COMFY]]) || [];
  const save = async (value: unknown) => {
    try {
      const r = await put<{ value: unknown }>('/api/prefs', { key: p.key, value });
      queryClient.setQueryData<Pref[]>(['prefs'], ps => ps?.map(x => x.key === p.key ? { ...x, value: r.value } : x));
      setV(local(p, r.value));  // as stored (tidied, or the default)
      setState({ ok: true }); setTimeout(() => setState(x => x.ok ? {} : x), 1200);
      APPLY[p.key]?.();
    } catch (e) { setState({ error: errorText(e) }); }
  };
  const enter = (e: React.KeyboardEvent) => { if (e.key === 'Enter') save(v); };
  const field = p.kind === 'loras' ? <LorasField v={v} setV={setV} save={x => { setV(x); if (x.every(l => l.name)) save(x); }} names={listed} disabled={off} />
    : p.kind in COMFY ? <SearchSelect value={String(p.value) || OWN} allowDeselect={false} nothingFoundMessage="Not in ComfyUI"
        data={[...(p.kind === 'checkpoint' ? [OWN] : []), ...new Set([...listed, ...(p.value ? [String(p.value)] : [])])]}
        onChange={x => x && save(x === OWN ? '' : x)} error={!!state.error} disabled={off} aria-label={p.label} />
    : p.kind === 'bool' ? <Switch checked={!!v} disabled={off} onChange={e => { setV(e.currentTarget.checked); save(e.currentTarget.checked); }} aria-label={p.label} />
    : p.kind === 'select' ? <Select value={String(v)} allowDeselect={false} disabled={off} data={p.options.map(o => ({ value: String(o), label: `${o}×` }))} onChange={x => x && save(Number(x))} aria-label={p.label} />
    : p.kind === 'int' || p.kind === 'float' ? <NumberInput value={v} disabled={off} min={p.min ?? undefined} max={p.max ?? undefined} step={p.kind === 'int' ? 1 : 0.05}
        decimalScale={p.kind === 'int' ? 0 : 3} onChange={setV} onBlur={() => save(v)} onKeyDown={enter} error={!!state.error} aria-label={p.label} />
    : <TextInput value={v} onChange={e => setV(e.currentTarget.value)} onBlur={() => save(v)} onKeyDown={enter}
        error={!!state.error} disabled={off} autoComplete="off" spellCheck={false} aria-label={p.label} />;
  return <div className={s.row} data-off={off || undefined}>
    <label>{p.label}</label>
    <Group gap={8} wrap="nowrap" align="flex-start"><div className={s.field}>{field}</div>
      <div className={s.auto}><GhostButton title={`Back to ${shown(p, p.default)}`} style={{ visibility: same(p.value, p.default) ? 'hidden' : undefined }}
        disabled={off} onClick={() => save(null)}>Auto</GhostButton></div></Group>
    <Text size="xs" className={s.hint} c={state.error ? 'red.4' : state.ok ? 'green.4' : 'dimmed'}>{state.error || (state.ok ? 'Saved' : p.hint)}</Text>
  </div>;
}

/** One page: its settings under their headings, in the order listed; one that needs another unset shows disabled. */
function Page({ prefs, all }: { prefs: Pref[]; all: Pref[] }) {
  const unset = (key: string) => { const x = all.find(q => q.key === key); return !x || !x.value; };
  const sections = [...new Set(prefs.map(p => p.section))];
  return <>{sections.map(sec => <section key={sec} className={s.section}>
    {sec && <h3>{sec}</h3>}
    {prefs.filter(p => p.section === sec).map(p => <Row key={p.key} p={p} off={!!p.needs && unset(p.needs)} />)}
  </section>)}</>;
}

export function Settings() {
  const open = useSession(x => x.settings), set = useSession(x => x.set);
  const phone = useMediaQuery('(max-width: 48em)');
  const { data } = usePrefs();
  useEffect(() => { if (open) refresh.prefs(); }, [open]);
  const pages = [...new Set((data || []).map(p => p.group))];
  const [page, setPage] = useState<string | null>(null);
  const current = page && pages.includes(page) ? page : pages[0];
  return <Modal opened={open} onClose={() => set({ settings: false })} size={940} fullScreen={phone} padding={0}
    classNames={{ header: s.header }} title={<>Settings <Text span size="xs" c="dimmed" ml={10}>Saved as you change them</Text></>}>
    {data && <Tabs value={current} onChange={setPage} orientation={phone ? 'horizontal' : 'vertical'} classNames={{ root: s.tabs, list: s.list, tab: s.tab, tabLabel: s.tabLabel, panel: s.panel }}>
      <Tabs.List>{pages.map(g => <Tabs.Tab key={g} value={g} leftSection={<Icon name={PAGES[g] ?? 'settings'} size={16} />}>{g}</Tabs.Tab>)}</Tabs.List>
      {pages.map(g => <Tabs.Panel key={g} value={g}><Page prefs={data.filter(p => p.group === g)} all={data} /></Tabs.Panel>)}
    </Tabs>}
  </Modal>;
}
