// The settings on a template's box, as a window asks for them: what they are for a file, what was changed here, the model
// files still needed, and their rows (those the user keeps in More settings in a window of their own). Shared by the
// windows that queue a template (Apply.tsx, and extensions': useTemplate).
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { ApplySetting, ApplySettings } from '../../api/types';
import { FormRow, MoreSettings, ValueField } from '../../ui';
import { useStoredOnly } from '../archive/stored';
import { MemoryNote } from '../task/MemoryNote';
import { useInMore } from '../task/more';
import { usePlanned } from '../task/planned';
import { TaskNotices } from '../task/TaskNotices';

/** key, load: the settings, and what they are asked by (null: not known yet for which file). had: the changes as they
 * were left. */
export function useTemplateForm(key: unknown[] | null, load: () => Promise<ApplySettings>, had: Record<string, unknown> = {}) {
  const { data, error } = useQuery({ queryKey: ['apply-settings', ...(key ?? [])], enabled: !!key, gcTime: 0, queryFn: load });
  // what was changed here; the rest as the template has it (a refresh, after a download, keeps the changes)
  const [edits, setEdits] = useState<Record<string, unknown>>(had);
  // a missing file a setting names is needed only while that setting still names it
  const missing = data?.missing.filter(m => !m.setting || (m.setting in edits ? edits[m.setting] : data.settings.find(s => s.name === m.setting)?.value) === m.name);
  const blocked = !!missing?.length;
  // loaded from the archive or backup: the template's own files while their setting still names them, and any file picked here
  const picked = useStoredOnly((data?.settings ?? []).map(s => { const v = s.name in edits ? edits[s.name] : s.value; return typeof v === 'string' ? v : null; }));
  const archived = [...new Set([...(data?.archived ?? []).filter(m => !m.setting || (m.setting in edits ? edits[m.setting] : data!.settings.find(s => s.name === m.setting)?.value) === m.name).map(m => m.name), ...picked])];
  const valueOf = (s: ApplySetting) => s.name in edits ? edits[s.name] : s.value;
  // a low-noise model follows the high-noise one chosen (its file of the same name): asked for only where there is none
  type Follows = { setting: string; pairs: Record<string, string> };
  const follows = (s: ApplySetting) => s.follows as Follows | null | undefined;
  const led = (s: ApplySetting, v: unknown) => Object.fromEntries((data?.settings ?? []).flatMap(f => {
    const to = follows(f)?.setting === s.name ? follows(f)!.pairs[String(v)] : undefined;
    return to ? [[f.name, to]] : [];
  }));
  const following = (s: ApplySetting) => {
    const f = follows(s), high = f && data?.settings.find(x => x.name === f.setting);
    return !!f && !!high && f.pairs[String(valueOf(high))] === valueOf(s);
  };
  const fields = data?.settings.filter(s => !s.random && !following(s)) ?? [];
  const holds = (f: string) => data?.settings.find(s => valueOf(s) === f);
  const lighter = (use: Record<string, string>) => setEdits(x => ({ ...x, ...Object.fromEntries(Object.entries(use).flatMap(([f, u]) => { const s = holds(f); return s ? [[s.name, u]] : []; })) }));
  const set = (s: ApplySetting, v: unknown) => setEdits(x => ({ ...x, [s.name]: v, ...led(s, v) }));
  const edited = Object.entries(edits).some(([k, v]) => v !== undefined && v !== data?.settings.find(s => s.name === k)?.value);
  /** What was changed, as it is sent. */
  const changed = Object.fromEntries(Object.entries(edits).filter(([, v]) => v !== undefined));
  return { data, error, edits, setEdits, set, edited, changed, missing, blocked, archived, valueOf, fields, holds, lighter };
}
export type TemplateForm = ReturnType<typeof useTemplateForm>;

/** What the engine lacks for them, and their rows. special: a row drawn by the window itself (null: as any); without:
 * those the window asks for in a way of its own. */
export function TemplateSettings({ form, special, without = [] }: { form: TemplateForm; special?: (s: ApplySetting) => React.ReactNode; without?: string[] }) {
  const { data, error, edits, set, missing, archived, valueOf } = form, inMore = useInMore();
  const fields = form.fields.filter(s => !without.includes(s.name));
  const row = (s: ApplySetting) => special?.(s) ?? <FormRow key={s.name} label={s.name} tip={s.tip}>
    <ValueField s={s} value={valueOf(s)} onChange={v => set(s, v)} /></FormRow>;
  return <>
    <TaskNotices error={error} missing={missing} archived={archived} onFilesChanged={() => void queryClient.invalidateQueries({ queryKey: ['apply-settings'] })} />
    {data && !data.settings.length && <FormRow full>This template has no settings to change.</FormRow>}
    {fields.filter(s => !inMore(s.field)).map(row)}
    {!!fields.length && <FormRow full><MoreSettings changed={fields.filter(s => inMore(s.field) && s.name in edits && edits[s.name] !== s.value).length}>
      {fields.filter(s => inMore(s.field)).map(row)}</MoreSettings></FormRow>}
  </>;
}

/** The settings of a template for a picture (none yet: null; 0: one that works from words), for a view that queues it in a way of its own. had: those
 * changed, as they were left. */
export const useTemplate = (path: string, picture: number | null, had?: Record<string, unknown>): TemplateForm =>
  useTemplateForm(picture != null && path ? [path, picture] : null, () => ok(client.GET('/api/apply/{iid}/settings', { params: { path: { iid: picture! }, query: { path } } })), had);

/** What a job of it asks of the machine, when that is worth knowing first, with the lighter file to use instead. pictures:
 * those of the job; values: its settings that the form does not have. */
export function TemplateMemory({ form, path, pictures, values = {} }: { form: TemplateForm; path: string; pictures: number[]; values?: Record<string, unknown> }) {
  const said = JSON.stringify([path, pictures, { ...form.changed, ...values }]);
  const body = useMemo(() => { const [p, ids, v] = JSON.parse(said) as [string, number[], Record<string, unknown>]; return ids.length || p ? { path: p, image_ids: ids, values: v, artifact: null, retry: false } : null; }, [said]);
  const { plan } = usePlanned(form.data ? body : null, form.blocked, (b, signal) => ok(client.POST('/api/apply/plan', { body: b, signal })));
  return plan?.memory ? <MemoryNote note={plan.memory} can={(f, u) => !!form.holds(f)?.options?.includes(u)} onUse={form.lighter} /> : null;
}
