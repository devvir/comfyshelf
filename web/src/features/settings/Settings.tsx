// The settings window (the gear): every setting by group; a change is saved and applies at once.
import { useEffect, useState } from 'react';
import { Group, Modal, NumberInput, Select, Switch, Text, TextInput } from '@mantine/core';
import { errorText, put } from '../../api/client';
import { queryClient, refresh, useComfyOptions, usePrefs } from '../../api/queries';
import type { Pref } from '../../api/types';
import { useSession } from '../../store/session';
import { GhostButton } from '../../components/GhostButton';
import s from './Settings.module.css';

const shown = (p: Pref, v: any) => p.kind === 'names' || p.kind === 'cuts' ? (v as unknown[]).join(', ') : p.kind === 'checkpoint' && !v ? OWN : String(v);
const OWN = "Each image's own";
const COMFY = { checkpoint: 'checkpoints', sampler: 'samplers', scheduler: 'schedulers' } as const;  // kinds listing one of ComfyUI's
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

// what else changes on screen when a setting does
const APPLY: Record<string, () => void> = {
  sidebar_prompts: () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
  star_cuts: () => refresh.images(),
  comfy_url: () => refresh.queue(),
  scores: () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
};

function Row({ p }: { p: Pref }) {
  const [v, setV] = useState<any>(p.kind === 'bool' ? p.value : shown(p, p.value));
  const [state, setState] = useState<{ ok?: boolean; error?: string }>({});
  useEffect(() => { setV(p.kind === 'bool' ? p.value : shown(p, p.value)); }, [p.value]);  // eslint-disable-line react-hooks/exhaustive-deps
  const save = async (value: unknown) => {
    try {
      const r = await put<{ value: unknown }>('/api/prefs', { key: p.key, value });
      queryClient.setQueryData<Pref[]>(['prefs'], ps => ps?.map(x => x.key === p.key ? { ...x, value: r.value } : x));
      setV(p.kind === 'bool' ? r.value : shown(p, r.value));  // as stored (tidied, or the default)
      setState({ ok: true }); setTimeout(() => setState(x => x.ok ? {} : x), 1200);
      APPLY[p.key]?.();
    } catch (e) { setState({ error: errorText(e) }); }
  };
  const comfy = useComfyOptions(p.kind in COMFY).data;
  const field = p.kind in COMFY ? <Select value={String(p.value) || OWN} allowDeselect={false} searchable nothingFoundMessage="Not in ComfyUI"
        data={[...(p.kind === 'checkpoint' ? [OWN] : []), ...new Set([...(comfy?.[COMFY[p.kind as keyof typeof COMFY]] || []), ...(p.value ? [String(p.value)] : [])])]}
        onChange={x => x && save(x === OWN ? '' : x)} error={!!state.error} aria-label={p.label} />
    : p.kind === 'bool' ? <Switch checked={!!v} onChange={e => { setV(e.currentTarget.checked); save(e.currentTarget.checked); }} aria-label={p.label} />
    : p.kind === 'select' ? <Select value={String(v)} allowDeselect={false} data={p.options.map(o => ({ value: String(o), label: `${o}×` }))} onChange={x => x && save(Number(x))} aria-label={p.label} />
    : p.kind === 'int' || p.kind === 'float' ? <NumberInput value={v} min={p.min ?? undefined} max={p.max ?? undefined} step={p.kind === 'int' ? 1 : 0.05}
        decimalScale={p.kind === 'int' ? 0 : 3} onChange={setV} onBlur={() => save(v)} onKeyDown={e => { if (e.key === 'Enter') save(v); }} error={!!state.error} aria-label={p.label} />
    : <TextInput value={v} onChange={e => setV(e.currentTarget.value)} onBlur={() => save(v)} onKeyDown={e => { if (e.key === 'Enter') save(v); }}
        error={!!state.error} autoComplete="off" spellCheck={false} aria-label={p.label} />;
  return <div className={s.row}>
    <label>{p.label}</label>
    <Group gap={8} wrap="nowrap"><div style={{ flex: 1 }}>{field}</div>
      <GhostButton title={`Back to ${shown(p, p.default)}`} style={{ visibility: same(p.value, p.default) ? 'hidden' : undefined }}
        onClick={() => save(null)}>Default</GhostButton></Group>
    <Text size="xs" className={s.hint} c={state.error ? 'red.4' : state.ok ? 'green.4' : 'dimmed'}>{state.error || (state.ok ? 'Saved' : p.hint)}</Text>
  </div>;
}

export function Settings() {
  const open = useSession(x => x.settings), set = useSession(x => x.set);
  const { data } = usePrefs();
  useEffect(() => { if (open) refresh.prefs(); }, [open]);
  const groups = [...new Set((data || []).map(p => p.group))];
  return <Modal opened={open} onClose={() => set({ settings: false })} size={660} title={<>Settings <Text span size="xs" c="dimmed" ml={10}>Saved as you change them</Text></>}>
    {groups.map(g => <section key={g} className={s.section}><h3>{g}</h3>{data!.filter(p => p.group === g).map(p => <Row key={p.key} p={p} />)}</section>)}
  </Modal>;
}
