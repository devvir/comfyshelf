// The settings window (the gear): a page per part of the app, its settings under headings. A change is saved
// and applies at once.
import { useEffect, useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { queryClient, refresh, useAutoPreview, useComfyOptions, usePrefs } from '../../api/queries';
import type { Pref, PrefLora } from '../../api/types';
import { useSession } from '../../store/session';
import { shortName } from '../../lib/format';
import {
  AutoButton, ComfySelect, Dialog, Dropdown, FormRow, FormSection, Hint, LoraList, NumberField, SidebarLayout, TextField, Toggle, usePhone, type IconName,
} from '../../ui';

const OWN = "Each image's own", BEST = 'Best installed', PLAIN = 'Plain resize', CUSTOM = 'Custom';
const COMFY = { checkpoint: 'checkpoints', sampler: 'samplers', scheduler: 'schedulers', loras: 'loras', upscaler: 'upscalers' } as const;  // kinds listing one of ComfyUI's
const pairs = (p: Pref) => p.options as [string, string][];  // a choice's or preset's (value, label)
const label = (p: Pref, v: string) => pairs(p).find(o => o[0] === v)?.[1] ?? v;

const shown = (p: Pref, v: any): string =>
  p.kind === 'names' || p.kind === 'cuts' ? (v as unknown[]).join(', ')
  : p.kind === 'loras' ? (v as PrefLora[]).map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') || 'none'
  : p.kind === 'checkpoint' && !v ? OWN : p.kind === 'upscaler' ? (v === '-' ? PLAIN : v || BEST)
  : p.kind === 'choice' ? label(p, v) : String(v);
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const local = (p: Pref, v: any) => p.kind === 'bool' || p.kind === 'loras' ? v : shown(p, v);  // what the field edits

// what else changes on screen when a setting does
const APPLY: Record<string, () => void> = {
  'gallery.sidebar.prompts': () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
  'gallery.scores.star_cuts': () => refresh.images(),
  'comfy.server.url': () => refresh.queue(),
  'gallery.scores.on': () => queryClient.invalidateQueries({ queryKey: ['facets'] }),
};

/** One setting: its field by kind, saved as you change it (text and numbers when you leave them). */
function Setting({ p, off }: { p: Pref; off: boolean }) {
  const [v, setV] = useState<any>(local(p, p.value));
  const [status, setStatus] = useState<{ ok?: boolean; error?: string }>({});
  useEffect(() => { setV(local(p, p.value)); }, [p.value]);  // eslint-disable-line react-hooks/exhaustive-deps
  const listed = useComfyOptions(p.kind in COMFY).data?.[COMFY[p.kind as keyof typeof COMFY]] || [];
  const save = async (value: unknown) => {
    try {
      const r = await ok(client.PUT('/api/prefs', { body: { key: p.key, value } }));
      queryClient.setQueryData<Pref[]>(['prefs'], ps => ps?.map(x => x.key === p.key ? { ...x, value: r.value } : x));
      setV(local(p, r.value));  // as stored (tidied, or the default)
      setStatus({ ok: true }); setTimeout(() => setStatus(x => x.ok ? {} : x), 1200);
      APPLY[p.key]?.();
      if (p.kind === 'preset' || hasPreset(p.group)) refresh.prefs();  // a preset sets its page; a change may make it Custom
    } catch (e) { setStatus({ error: errorText(e) }); }
  };
  const field = p.kind === 'preset' ? <Dropdown value={String(p.value ?? '')} auto={CUSTOM} data={pairs(p).map(([value, l]) => ({ value, label: l }))}
        onChange={x => x && save(x)} aria-label={p.label} />
    : p.kind === 'choice' ? <Dropdown value={String(p.value ?? '')} disabled={off} aria-label={p.label}
        data={pairs(p).filter(o => o[0]).map(([value, l]) => ({ value, label: l }))} auto={pairs(p).find(o => !o[0])?.[1]} onChange={save} />
    : p.kind === 'upscaler' ? <ComfySelect value={String(p.value ?? '')} disabled={off} auto={BEST} aria-label={p.label}
        data={[{ value: '-', label: PLAIN }, ...listed.map(f => ({ value: f, label: f }))]} onChange={save} />
    : p.kind === 'loras' ? <LoraList value={v} names={listed} disabled={off} onChange={setV}
        onCommit={x => { setV(x); if (x.every(l => l.name)) save(x); }} />
    : p.kind in COMFY ? <ComfySelect value={String(p.value)} data={listed} auto={p.kind === 'checkpoint' ? OWN : undefined}
        onChange={save} error={!!status.error} disabled={off} aria-label={p.label} />
    : p.kind === 'bool' ? <Toggle checked={!!v} disabled={off} label={p.label} onChange={x => { setV(x); save(x); }} />
    : p.kind === 'select' ? <Dropdown value={String(v)} disabled={off} data={p.options.map(o => ({ value: String(o), label: `${o}×` }))}
        onChange={x => save(Number(x))} aria-label={p.label} />
    : p.kind === 'int' || p.kind === 'float' ? <NumberField kind={p.kind} value={v} disabled={off} min={p.min ?? undefined} max={p.max ?? undefined}
        onChange={setV} onCommit={save} error={!!status.error} aria-label={p.label} />
    : <TextField value={v} disabled={off} onChange={setV} onCommit={save} error={!!status.error} aria-label={p.label}
        type={p.kind === 'secret' ? 'password' : undefined} />;
  return <FormRow label={p.label} hint={p.hint} status={status} disabled={off}
    action={p.kind !== 'preset' && <AutoButton active={!same(p.value, p.default)} title={`Back to ${shown(p, p.default)}`} disabled={off} onClick={() => save(null)} />}>
    {field}
  </FormRow>;
}

const hasPreset = (group: string) => !!queryClient.getQueryData<Pref[]>(['prefs'])?.some(x => x.kind === 'preset' && x.group === group);

/** Under Auto enhance's minimums: how many recent images they'd let through. */
function AutoPreviewLine({ all }: { all: Pref[] }) {
  const key = all.filter(p => p.section === 'Quality' && p.group === 'Auto enhance').map(p => p.value);
  const { data: d } = useAutoPreview(key);
  if (!d || !d.of) return null;
  const why = [d.failed.stars && `${d.failed.stars} on stars`, d.failed.aesthetic && `${d.failed.aesthetic} on aesthetic`,
    d.failed.match && `${d.failed.match} on match`, d.unscored && `${d.unscored} unscored`].filter(Boolean).join(', ');
  return <FormRow full><Hint>{d.passed} of your last {d.of} would pass{why ? ` · out: ${why}` : ''} · batches aside</Hint></FormRow>;
}
const EXTRA: Record<string, (all: Pref[]) => React.ReactNode> = { 'Auto enhance/Quality': all => <AutoPreviewLine all={all} /> };

/** A page: its settings under their headings, in the order listed; one that needs another unset shows disabled. */
function Page({ prefs, all }: { prefs: Pref[]; all: Pref[] }) {
  const unset = (key: string) => !all.find(q => q.key === key)?.value;
  return <>{[...new Set(prefs.map(p => p.section))].map(sec => <FormSection key={sec} title={sec} labelWidth={200}>
    {prefs.filter(p => p.section === sec).map(p => <Setting key={p.key} p={p} off={!!p.needs && unset(p.needs)} />)}
    {EXTRA[`${prefs[0].group}/${sec}`]?.(all)}
  </FormSection>)}</>;
}

export function Settings() {
  const open = useSession(x => x.settings), set = useSession(x => x.set);
  const phone = usePhone();
  const { data } = usePrefs();
  useEffect(() => { if (open) refresh.prefs(); }, [open]);
  const [page, setPage] = useState<string | null>(null);
  const pages = [...new Set((data || []).map(p => p.group))];
  return <Dialog opened={open} onClose={() => set({ settings: false })} size={940} fullScreen={phone} flush title="Settings" subtitle="Saved as you change them">
    {data && <SidebarLayout value={page} onChange={setPage}
      pages={pages.map(g => ({ key: g, label: g, icon: data.find(p => p.group === g)!.icon as IconName, content: <Page prefs={data.filter(p => p.group === g)} all={data} /> }))} />}
  </Dialog>;
}
