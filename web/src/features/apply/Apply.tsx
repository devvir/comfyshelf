// The Enhance menu's window for a template that works on a file (Extend, Slower...): the settings on the template's
// box, to change before it is queued for the file, or for each file chosen, and the seeds as New task offers them.
// Open in canvas shows the whole template with the file in it. The settings come from the template itself
// (routes/applying.py). Built from the shared task pieces: TaskNotices, ValueField, SeedsPicker, QueueFooter.
import { useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { queryClient } from '../../api/queries';
import { client, errorText, ok } from '../../api/client';
import type { ApplySetting } from '../../api/types';
import { Dialog, DialogBody, DialogHeader, DialogLayout, FormGrid, FormRow, GhostButton, KeepOriginal, MoreSettings, PictureOrder, PointPicker, QueueFooter, SeedsPicker, Thumb, type Point, type Seeds, useDirty, ValueField } from '../../ui';
import { useStoredOnly } from '../archive/stored';
import { openApplied } from '../canvas/actions';
import { whyBlocked } from '../task/blocked';
import { OpenedWindows, openedWindows, useDraft } from '../task/opened';
import { MemoryNote } from '../task/MemoryNote';
import { usePlanned } from '../task/planned';
import { TaskNotices } from '../task/TaskNotices';
import { usePicked } from './picked';
import { useSeedDefaults } from '../task/seeds';
import { useInMore } from '../task/more';
import { queue, settingsOf, useApply, type ApplyRequest } from './applying';

/** How many jobs a choice of seeds makes for each file (a range counts its seeds; one that does not read counts as one). */
function perFile(s: Seeds): number {
  if (s.mode === 'same') return 1;
  if (s.mode === 'random') return s.count;
  return s.spec.split(/[,\s]+/).filter(Boolean).reduce((n, p) => {
    const m = /^(\d+)(?:-(\d+))?$/.exec(p);
    return n + (m ? Math.abs(Number(m[2] ?? m[1]) - Number(m[1])) + 1 : 1);
  }, 0) || 1;
}

const windows = openedWindows<ApplyRequest>('apply');

/** Closes the template's window shown (a failure inside it: its report's Close). */
export const closeApply = windows.closeShown;

export function Apply() {
  const req = useApply(a => a.req);
  // each request a window of its own: it starts from the template, not from the last window's choices
  return <OpenedWindows of={windows} title={r => r.menu} req={req} clear={() => useApply.setState({ req: null })}>
    {(it, done) => <Dialog opened onClose={done} size={820}>{/* room for a frame to click on and the files a template needs; a smaller screen: as wide as it is */}
      <Window req={it} close={done} />
    </Dialog>}
  </OpenedWindows>;
}

/** The form beside the file it is for; several pictures have a row of their own in the form instead (thumb undefined). */
const Beside = ({ thumb, children }: { thumb?: string | null; children: React.ReactNode }) =>
  thumb === undefined ? <>{children}</> : <DialogLayout aside={<Thumb src={thumb} />}>{children}</DialogLayout>;

type Draft = { edits: Record<string, unknown>; keep: boolean; seeds: Seeds; seedsSet: boolean; order?: number[] };

function Window({ req, close }: { req: ApplyRequest; close: () => void }) {
  const [had, saveDraft] = useDraft<Draft>();  // as it was before the page was read again
  const { data, error } = useQuery({ queryKey: ['apply-settings', req.path, req.it.id, req.opened], gcTime: 0, queryFn: () => settingsOf(req) });
  // what was changed here; the rest as the template has it (a refresh, after a download, keeps the changes)
  const [edits, setEdits] = useState<Record<string, unknown>>(had?.edits ?? {}), [busy, setBusy] = useState(false), [failed, setFailed] = useState<string | null>(null);
  const inMore = useInMore();
  const [keep, setKeep] = useState(had?.keep ?? false);  // the file it is applied to stays in the gallery too (the result's artifact either way)
  // one result from several pictures: their order, which the prompt goes by
  const both = req.together, [order, setOrder] = useState(had?.order ?? req.ids), moved = order.join() !== req.ids.join(), ids = both ? order : req.ids;
  // a missing file a setting names is needed only while that setting still names it
  const missing = data?.missing.filter(m => !m.setting || (m.setting in edits ? edits[m.setting] : data.settings.find(s => s.name === m.setting)?.value) === m.name);
  const blocked = !!missing?.length;
  // loaded from the archive or backup: the template's own files while their setting still names them, and any file picked here
  const picked = useStoredOnly((data?.settings ?? []).map(s => { const v = s.name in edits ? edits[s.name] : s.value; return typeof v === 'string' ? v : null; }));
  const archived = [...new Set([...(data?.archived ?? []).filter(m => !m.setting || (m.setting in edits ? edits[m.setting] : data!.settings.find(s => s.name === m.setting)?.value) === m.name).map(m => m.name), ...picked])];
  const start = useSeedDefaults(1), [chosenSeeds, setSeeds] = useState<Seeds>(had?.seeds ?? start), [seedsSet, setSeedsSet] = useState(had?.seedsSet ?? false);
  useEffect(() => { saveDraft(seedsSet || keep || moved || Object.keys(edits).length ? { edits, keep, seeds: chosenSeeds, seedsSet, order } : undefined); }, [edits, keep, chosenSeeds, seedsSet, moved, order, saveDraft]);
  // a try made again starts on its own seed; otherwise the seeds as New task starts them, until changed here
  const seeds = seedsSet || data?.seed == null ? chosenSeeds : { ...chosenSeeds, mode: 'same' as const };
  const seeded = !!data?.settings.some(s => s.random);  // a seed on the box: chosen below, as in New task
  const valueOf = (s: ApplySetting) => s.name in edits ? edits[s.name] : s.value;
  const n = (both ? 1 : req.ids.length) * (seeded ? perFile(seeds) : 1);
  const send = async (front: boolean) => {
    if (busy) return;
    setBusy(true); setFailed(null);
    const changed = Object.fromEntries(Object.entries(edits).filter(([, v]) => v !== undefined));
    const chosen = seeds.mode === 'same' ? { ...seeds, mode: 'list' as const, spec: String(data?.seed) } : seeds;  // this same seed: the try's own
    try { await queue({ ...req, ids }, front, changed, chosen, keep); close(); }
    catch (e) { setFailed(errorText(e)); }
    finally { setBusy(false); }
  };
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
  // changed here and not queued: closing the window asks first
  useDirty(!busy && (seedsSet || keep || moved || Object.entries(edits).some(([k, v]) => v !== undefined && v !== data?.settings.find(s => s.name === k)?.value)));
  const pointsOf = (s: ApplySetting): Point[] => { try { const v = JSON.parse(String(valueOf(s) || '[]')); return Array.isArray(v) ? v : []; } catch { return []; } };
  const unpicked = fields.find(s => s.points && !pointsOf(s).length);  // where a person is, not clicked yet
  const unwritten = !!both && fields.some(s => s.name === 'Prompt' && !String(valueOf(s) ?? '').trim());  // its scene is the user's to write: no picture's prompt says it
  const pick = fields.find(s => s.points), clicked = pick && pointsOf(pick).length ? JSON.stringify(pointsOf(pick)) : null;
  const found = usePicked(req.it.id, req.artifact, blocked ? null : clicked);  // who that click picks (needs the files the window offers)
  // what the first file's job asks of the machine, as the window stands
  const ready = !!data && !unpicked;
  const asked = useMemo(() => ready ? { path: req.path, image_ids: both ? order : req.ids.slice(0, 1), artifact: req.artifact ?? null, retry: !!req.retry, values: edits } : null,
    [ready, req, both, order, edits]);
  const { plan } = usePlanned(asked, blocked, (body, signal) => ok(client.POST('/api/apply/plan', { body, signal })));
  const holds = (f: string) => data?.settings.find(s => valueOf(s) === f);
  const lighter = (use: Record<string, string>) => setEdits(x => ({ ...x, ...Object.fromEntries(Object.entries(use).flatMap(([f, u]) => { const s = holds(f); return s ? [[s.name, u]] : []; })) }));
  // a setting's row; those the user keeps in More settings are in its own window
  const row = (s: ApplySetting) => s.points
            ? <FormRow key={s.name} label={s.name} tip={s.tip}>
                <PointPicker label={`First frame: click the ${s.name.toLowerCase()}`} value={pointsOf(s)} max={1}
                  src={`/api/apply/${req.it.id}/first-frame${req.artifact != null ? `?artifact=${req.artifact}` : ''}`}
                  shown={s === pick ? found.src : null} busy={s === pick && found.busy}
                  hint={s !== pick || !pointsOf(s).length ? `Click the ${s.name.toLowerCase()}` : found.busy ? `Finding the ${s.name.toLowerCase()}...`
                    : found.error ?? (found.src ? 'The bright part is who was found.' : `Click the ${s.name.toLowerCase()}`)}
                  onChange={v => setEdits(x => ({ ...x, [s.name]: JSON.stringify(v) }))} /></FormRow>
            : <FormRow key={s.name} label={s.name} tip={s.tip}>
                <ValueField s={s} value={valueOf(s)} onChange={v => setEdits(x => ({ ...x, [s.name]: v, ...led(s, v) }))} /></FormRow>;
  return <>
      <DialogHeader title={data?.title || req.menu} onClose={close} />
      <DialogBody><Beside thumb={both ? undefined : req.it.thumb}>
        <FormGrid>
          {both && <FormRow label="Pictures" tip="The pictures the video is made from. Drag one to change their order.">
            <PictureOrder pictures={order.map(id => both.pictures.find(p => p.id === id)!)} name={i => both.names[i] ?? `Picture ${i + 1}`} onOrder={setOrder} /></FormRow>}
          <TaskNotices error={error} missing={missing} archived={archived} onFilesChanged={() => void queryClient.invalidateQueries({ queryKey: ['apply-settings'] })} />
          {data && !data.settings.length && <FormRow full>This template has no settings to change.</FormRow>}
          {fields.filter(s => !inMore(s.field)).map(row)}
          {!!fields.length && <FormRow full><MoreSettings changed={fields.filter(s => inMore(s.field) && s.name in edits && edits[s.name] !== s.value).length}>
            {fields.filter(s => inMore(s.field)).map(row)}</MoreSettings></FormRow>}
          {seeded && <FormRow full><SeedsPicker value={seeds} onChange={v => { setSeeds(v); setSeedsSet(true); }} each={!both && req.ids.length > 1} note=""
            same={data?.seed != null ? `This same seed (${data.seed})` : ''} /></FormRow>}
          {both ? null : req.artifact == null ? <KeepOriginal value={keep} onChange={setKeep} />
            : req.retry && <KeepOriginal value={keep} onChange={setKeep} label="Keep the current video"
              tip="The video tried again stays in the gallery beside the new one. Off: it goes to the trash once the new video is made." />}
        </FormGrid>
      </Beside></DialogBody>
      <QueueFooter label={n > 1 ? `Queue ${n}` : 'Queue'} disabled={!data} why={whyBlocked({ missing: missing?.length, unpicked: unpicked?.name, unwritten })}
        busy={busy} onQueue={send} onClose={close}
        action={(both || req.ids.length === 1) && <GhostButton size="compact-sm" onClick={() => { close(); void openApplied(ids[0], req.path, req.artifact, ids.slice(1)); }}>Open in canvas</GhostButton>}
        status={failed ? <span className="bad">{failed}</span>
          : plan?.memory ? <MemoryNote note={plan.memory} can={(f, u) => !!holds(f)?.options?.includes(u)} onUse={lighter} />
          : !both && req.ids.length > 1 ? <small>The same settings for each video</small>
          : req.artifact != null ? <small>{req.retry ? 'From the video before this extension' : 'From this earlier version'}</small> : null} />
  </>;
}
