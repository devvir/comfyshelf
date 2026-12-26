// The settings window (the gear): a page per part of the app, its settings under headings. A change is saved
// and applies at once.
import { hopeful } from '../../api/hopeful';
import { prefSet } from '../../api/prefs';
import { matches, useToolSearch } from '../../app/tools';
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { queryClient, refresh, useAutoPreview, useComfyOptions, usePrefs } from '../../api/queries';
import type { Pref } from '../../api/types';
import { useSession } from '../../store/session';
import { useAccess } from '../access/AccessGate';
import { settingsPages } from '../../app/settingsPages';
import { kindOf, local, shown } from './kinds';
import {
  ask, AutoButton, Dialog, TabView, FormRow, FormSection, Hint, SidebarLayout, Text, usePhone, type IconName,
} from '../../ui';

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

// what else changes on screen when a setting does
const APPLY: Record<string, () => void> = {
  'gallery.scores.star_cuts': () => refresh.images(),
  'gallery.prompts.similar': () => refresh.arrived(),  // the gallery's rows by prompt
  'comfy.server.url': () => refresh.queue(),
  'gallery.scores.on': () => queryClient.invalidateQueries({ queryKey: [K.facets] }),
};

/** One setting: its field by kind, saved as you change it (text and numbers when you leave them). */
function Setting({ p, off }: { p: Pref; off: boolean }) {
  const [v, setV] = useState<any>(local(p, p.value));
  const [status, setStatus] = useState<{ ok?: boolean; error?: string }>({});
  useEffect(() => { setV(local(p, p.value)); }, [p.value]);  // eslint-disable-line react-hooks/exhaustive-deps
  const kind = kindOf(p), list = kind.lists?.(p);
  const listed = (useComfyOptions(!!list).data as Record<string, string[]> | undefined)?.[list ?? ''] || [];
  const save = async (value: unknown) => {
    if (p.ask && value === true && !await ask({ title: p.label, message: p.ask, action: 'Download' })) { setV(local(p, p.value)); return; }
    try {
      // every view that reads the setting has it at once (api/hopeful.ts); Auto (null) is whatever the server then says
      const r = await hopeful(value === null ? [] : prefSet(p.key, value), () => ok(client.PUT('/api/prefs', { body: { key: p.key, value } })));
      queryClient.setQueryData<Pref[]>([K.prefs], ps => ps?.map(x => x.key === p.key ? { ...x, value: r.value, set: r.set ?? x.set } : x));
      setV(local(p, r.value));  // as stored (tidied, or the default)
      setStatus({ ok: true }); setTimeout(() => setStatus(x => x.ok ? {} : x), 1200);
      APPLY[p.key]?.();
      if (p.kind === 'preset' || hasPreset(p.group)) refresh.prefs();  // a preset sets its page; a change may make it Custom
    } catch (e) {
      setStatus({ error: errorText(e) });
      if (typeof value === 'boolean') setV(local(p, p.value));  // a switch shows what is set; text stays as typed, to be corrected
    }
  };
  const field = <kind.Field p={p} v={v} setV={setV} save={save} off={off} listed={listed} error={!!status.error} />;
  return <FormRow label={p.label} tip={p.tip} hint={p.hint} status={status} disabled={off}
    action={kind.auto !== false && <AutoButton active={kind.auto ? kind.auto.active(p) : !same(p.value, p.default)}
      title={kind.auto ? kind.auto.title : `Back to ${shown(p, p.default)}`} disabled={off} onClick={() => save(null)} />}>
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
/** One group's settings, to show inside another view (Tools > Inspect has its engine setting). */
export function PrefsGroup({ group }: { group: string }) {
  const { data } = usePrefs();
  const prefs = data?.filter(p => p.group === group) ?? [];
  return prefs.length ? <Page prefs={prefs} all={data!} /> : null;
}

export function PrefsPage({ group }: { group: string }) {
  const { data } = usePrefs();
  const q = useToolSearch();  // the Tools search narrows the settings shown
  const prefs = data?.filter(p => p.group === group && matches(q, p.label, p.section, p.hint, p.tip)) ?? [];
  return <TabView tools={<Hint>Changes are saved immediately</Hint>}>
    {prefs.length > 0 ? <Page prefs={prefs} all={data!} /> : q && data ? <Text c="dimmed">No setting matches the search.</Text> : null}</TabView>;
}

export function Settings() {
  const open = useSession(x => x.settings), set = useSession(x => x.set);
  const phone = usePhone(), theirs = settingsPages.use();
  const { data } = usePrefs();
  useEffect(() => { if (open) refresh.prefs(); }, [open]);
  const [page, setPage] = useState<string | null>(null);
  const want = useSession(x => x.settingsPage);
  useEffect(() => { if (open && want) { setPage(want); set({ settingsPage: null }); } }, [open, want, set]);
  const { data: who } = useAccess();
  const root = who?.user?.role === 'root';
  // the machine's settings are root's; a user's own (New task's defaults, the gallery's pages) are everyone's to set
  const mine = (data || []).filter(p => p.place === 'settings' && (root || p.own));
  const pages = [...new Set(mine.map(p => p.group))];
  return <Dialog opened={open} onClose={() => set({ settings: false })} size={940} fullScreen={phone} flush title="Settings" subtitle="Changes are saved immediately">
    {data && <SidebarLayout value={page} onChange={setPage}
      pages={[...pages.map(g => ({ key: g, label: g, icon: data.find(p => p.group === g)!.icon as IconName, content: <Page prefs={mine.filter(p => p.group === g)} all={data} /> })),
        ...theirs.filter(x => root || !x.rootOnly).map(x => ({ key: x.key, label: x.label, icon: x.icon, content: <x.View /> }))]} />}
  </Dialog>;
}
