// The settings window (the gear): a page per part of the app, its settings under headings. A change is saved
// and applies at once.
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { queryClient, refresh, useAutoPreview, useComfyOptions, usePrefs } from '../../api/queries';
import type { Pref, PrefLora } from '../../api/types';
import { useSession } from '../../store/session';
import { useAccess } from '../access/AccessGate';
import { SETTINGS_PAGES } from '../../app/settingsPages';
import { shortName } from '../../lib/format';
import {
  ask, AutoButton, ChipGroup, ComfySelect, Dialog, TabView, Dropdown, FormRow, FormSection, Hint, LoraList, NumberField, SidebarLayout, TextField, Toggle, usePhone, type IconName,
} from '../../ui';

const OWN = "Each image's own", BEST = 'Best installed', PLAIN = 'Plain resize', CUSTOM = 'Custom';
const COMFY = { checkpoint: 'checkpoints', sampler: 'samplers', scheduler: 'schedulers', loras: 'loras', upscaler: 'upscalers' } as const;  // kinds listing one of ComfyUI's
const pairs = (p: Pref) => p.options as [string, string][];  // a choice's or preset's (value, label)
const label = (p: Pref, v: string) => pairs(p).find(o => o[0] === v)?.[1] ?? v;

/** A setting that may be left as each image's own (its default is none): a model, a sampler, a number of steps. */
const ownable = (p: Pref) => p.kind !== 'upscaler' && (p.default == null || p.default === '') && (p.kind in COMFY || p.kind === 'int' || p.kind === 'float');
const shown = (p: Pref, v: any): string =>
  p.kind === 'names' || p.kind === 'cuts' ? (v as unknown[]).join(', ')
  : p.kind === 'checks' ? (v as string[]).map(x => label(p, x)).join(', ') || 'none'
  : p.kind === 'loras' ? (v as PrefLora[]).map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') || 'none'
  : ownable(p) && (v == null || v === '') ? OWN : p.kind === 'upscaler' ? (v === '-' ? PLAIN : v || BEST)
  : p.kind === 'choice' ? label(p, v) : String(v);
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const local = (p: Pref, v: any) => p.kind === 'bool' || p.kind === 'loras' || p.kind === 'checks' ? v
  : (p.kind === 'int' || p.kind === 'float') && v == null ? '' : shown(p, v);  // what the field edits

// what else changes on screen when a setting does
const APPLY: Record<string, () => void> = {
  'gallery.scores.star_cuts': () => refresh.images(),
  'comfy.server.url': () => refresh.queue(),
  'gallery.scores.on': () => queryClient.invalidateQueries({ queryKey: [K.facets] }),
};

/** What a setting's field gets: the setting, the value being edited, and saving it. */
interface FieldProps { p: Pref; v: any; setV: (v: any) => void; save: (v: unknown) => void; off: boolean; listed: string[]; error: boolean }

// a field per kind of setting (prefs.py's S(..., kind)): a new kind is one more entry
const FIELDS: Record<string, (f: FieldProps) => React.ReactNode> = {
  preset: ({ p, save }) => <Dropdown value={String(p.value ?? '')} auto={CUSTOM} data={pairs(p).map(([value, l]) => ({ value, label: l }))}
    onChange={x => x && save(x)} aria-label={p.label} />,
  choice: ({ p, save, off }) => <Dropdown value={String(p.value ?? '')} disabled={off} aria-label={p.label}
    data={pairs(p).filter(o => o[0]).map(([value, l]) => ({ value, label: l }))} auto={pairs(p).find(o => !o[0])?.[1]} onChange={save} />,
  upscaler: ({ p, save, off, listed }) => <ComfySelect value={String(p.value ?? '')} disabled={off} auto={BEST} aria-label={p.label}
    data={[{ value: '-', label: PLAIN }, ...listed.map(f => ({ value: f, label: f }))]} onChange={save} />,
  loras: ({ v, setV, save, off, listed }) => <LoraList value={v} names={listed} disabled={off} onChange={setV}
    onCommit={x => { setV(x); if (x.every(l => l.name)) save(x); }} />,
  comfy: ({ p, save, off, listed, error }) => <ComfySelect value={String(p.value ?? '')} data={listed} auto={ownable(p) ? OWN : undefined}
    onChange={save} error={error} disabled={off} aria-label={p.label} />,
  bool: ({ p, v, setV, save, off }) => <Toggle checked={!!v} disabled={off} label={p.label} onChange={x => { setV(x); save(x); }} />,
  select: ({ p, v, save, off }) => <Dropdown value={String(v)} disabled={off} data={p.options.map(o => ({ value: String(o), label: `${o}×` }))}
    onChange={x => save(Number(x))} aria-label={p.label} />,
  // a number that may be left empty (each image's own) is saved as none when emptied
  int: ({ p, v, setV, save, off, error }) => <NumberField kind="int" value={v} disabled={off} min={p.min ?? undefined} max={p.max ?? undefined}
    onChange={setV} onCommit={x => save(ownable(p) && (x === '' || x == null) ? null : x)} error={error} aria-label={p.label} placeholder={ownable(p) ? OWN : undefined} />,
  float: ({ p, v, setV, save, off, error }) => <NumberField kind="float" value={v} disabled={off} min={p.min ?? undefined} max={p.max ?? undefined}
    onChange={setV} onCommit={x => save(ownable(p) && (x === '' || x == null) ? null : x)} error={error} aria-label={p.label} placeholder={ownable(p) ? OWN : undefined} />,
  checks: ({ p, save, off }) => <ChipGroup disabled={off} options={pairs(p)} value={p.value as string[]} onChange={save} label={p.label} />,
  text: ({ p, v, setV, save, off, error }) => <TextField value={v} disabled={off} onChange={setV} onCommit={save} error={error} aria-label={p.label} />,
  // an account's key: never sent back to the page; a new one replaces it, Auto (beside it) removes it
  secret: ({ p, v, setV, save, off, error }) => <TextField value={v} disabled={off} onChange={setV} error={error} aria-label={p.label}
    type="password" placeholder={p.set ? 'Saved' : undefined} onCommit={x => { if (String(x ?? '').trim()) save(x); }} />,
};

/** One setting: its field by kind, saved as you change it (text and numbers when you leave them). */
function Setting({ p, off }: { p: Pref; off: boolean }) {
  const [v, setV] = useState<any>(local(p, p.value));
  const [status, setStatus] = useState<{ ok?: boolean; error?: string }>({});
  useEffect(() => { setV(local(p, p.value)); }, [p.value]);  // eslint-disable-line react-hooks/exhaustive-deps
  const listed = useComfyOptions(p.kind in COMFY).data?.[COMFY[p.kind as keyof typeof COMFY]] || [];
  const save = async (value: unknown) => {
    if (p.ask && value === true && !await ask({ title: p.label, message: p.ask, action: 'Download' })) { setV(local(p, p.value)); return; }
    try {
      const r = await ok(client.PUT('/api/prefs', { body: { key: p.key, value } }));
      queryClient.setQueryData<Pref[]>([K.prefs], ps => ps?.map(x => x.key === p.key ? { ...x, value: r.value, set: r.set ?? x.set } : x));
      setV(local(p, r.value));  // as stored (tidied, or the default)
      setStatus({ ok: true }); setTimeout(() => setStatus(x => x.ok ? {} : x), 1200);
      APPLY[p.key]?.();
      if (p.kind === 'preset' || hasPreset(p.group)) refresh.prefs();  // a preset sets its page; a change may make it Custom
    } catch (e) { setStatus({ error: errorText(e) }); }
  };
  const Field = FIELDS[p.kind] ?? (p.kind in COMFY ? FIELDS.comfy : FIELDS.text);
  const field = <Field p={p} v={v} setV={setV} save={save} off={off} listed={listed} error={!!status.error} />;
  return <FormRow label={p.label} hint={p.hint} status={status} disabled={off}
    action={p.kind !== 'preset' && <AutoButton active={p.kind === 'secret' ? !!p.set : !same(p.value, p.default)}
      title={p.kind === 'secret' ? 'Remove the key' : `Back to ${shown(p, p.default)}`} disabled={off} onClick={() => save(null)} />}>
    {field}
  </FormRow>;
}

const hasPreset = (group: string) => !!queryClient.getQueryData<Pref[]>([K.prefs])?.some(x => x.kind === 'preset' && x.group === group);

/** Under Auto enhance's minimums: how many recent images they'd let through. */
function AutoPreviewLine({ all }: { all: Pref[] }) {
  const key = all.filter(p => p.section === 'Quality' && p.group === 'Auto enhance').map(p => p.value);
  const { data: d } = useAutoPreview(key);
  if (!d || !d.of) return null;
  const why = [d.failed.stars && `${d.failed.stars} on stars`, d.failed.aesthetic && `${d.failed.aesthetic} on aesthetic`,
    d.failed.match && `${d.failed.match} on match`, d.unscored && `${d.unscored} unscored`].filter(Boolean).join(', ');
  return <FormRow full><Hint>{d.passed} of your last {d.of} images would pass.{why ? ` Rejected: ${why}.` : ''} Batch limits are not counted.</Hint></FormRow>;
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

/** A page of settings shown by a tool (place="tools" in prefs.py): Enhance, Auto enhance. */
export function PrefsPage({ group }: { group: string }) {
  const { data } = usePrefs();
  const prefs = data?.filter(p => p.group === group) ?? [];
  return <TabView tools={<Hint>Changes are saved immediately</Hint>}>{prefs.length > 0 && <Page prefs={prefs} all={data!} />}</TabView>;
}

export function Settings() {
  const open = useSession(x => x.settings), set = useSession(x => x.set);
  const phone = usePhone();
  const { data } = usePrefs();
  useEffect(() => { if (open) refresh.prefs(); }, [open]);
  const [page, setPage] = useState<string | null>(null);
  const { data: who } = useAccess();
  const root = who?.user?.role === 'root';
  const pages = root ? [...new Set((data || []).filter(p => p.place === 'settings').map(p => p.group))] : [];  // the machine's settings: root's
  return <Dialog opened={open} onClose={() => set({ settings: false })} size={940} fullScreen={phone} flush title="Settings" subtitle="Changes are saved immediately">
    {data && <SidebarLayout value={page} onChange={setPage}
      pages={[...pages.map(g => ({ key: g, label: g, icon: data.find(p => p.group === g)!.icon as IconName, content: <Page prefs={data.filter(p => p.group === g)} all={data} /> })),
        ...SETTINGS_PAGES.filter(x => root || !x.rootOnly).map(x => ({ key: x.key, label: x.label, icon: x.icon, content: <x.View /> }))]} />}
  </Dialog>;
}
