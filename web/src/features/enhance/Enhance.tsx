// The Enhance window: a light second pass over images (Face, Hands, People: each one found and redrawn larger;
// Textures: a low-denoise pass; Upscale; Everything: one after the other) for one image, the selection, or everything
// shown. Whatever the settings (Tools > Enhance) say is only what the window starts with: the model, the sampling, each
// step and the upscaling on top are all set here. Ctrl+click in the menu queues at once (Shift+click: at
// the top), unless ComfyUI lacks something: then the window opens to say what, with a Download or Install beside each.
import { num, plural } from '../../lib/format';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Text } from '../../ui';
import { client, errorText, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient, refresh, useEnhanceInfo } from '../../api/queries';
import { whyBlocked } from '../task/blocked';
import { OpenedWindows, openedWindows, useDraft } from '../task/opened';
import { MemoryNote } from '../task/MemoryNote';
import { usePlanned } from '../task/planned';
import { TaskNotices } from '../task/TaskNotices';
import { useInMore } from '../task/more';
import type { EnhanceInfo, EnhanceStep } from '../../api/types';
import { shortName } from '../../lib/format';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import { autoOpenPreview, useSession, type EnhanceRequest } from '../../store/session';
import { ui } from '../../store/ui';
import {
  ComfySelect, Dialog, DialogBody, DialogLayout, Dropdown, FormGrid, FormRow, Hint, KeepOriginal, MoreSettings, NumberField, QueueFooter, ScopePicker, TextField, Thumb, Toggle, useDirty,
  toast, toastError,
} from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';

const blocked = (t: EnhanceInfo) => !t.comfy.ok || !!t.problem || t.missing.some(m => !m.optional);

async function submit(t: EnhanceInfo, ids: number[], body: Record<string, unknown>, front: boolean): Promise<boolean> {
  const r = await ok(client.POST('/api/enhance', { body: { image_ids: ids, kind: t.kind, front, ...body } }));
  if (r.error && !r.sent) throw new Error(r.error);
  const skipped = r.exists + r.queued + r.failed;
  toast(`${plural(r.sent, `${t.label} job`)} queued${front ? ' at the top' : ''}.${skipped ? ` ${plural(skipped, 'image')} skipped.` : ''}`);
  if (r.error) toast(`Queueing stopped: ${r.error}`);
  if (r.sent) { autoOpenPreview(); refresh.queue(); }
  return r.sent > 0;
}

type StepOpts = { denoise: number | string; add: string; scale?: string; upscaler?: string | null; detector?: string | null };
const DETAIL = ['face', 'hands', 'people'];  // found by a detector
const PLAIN = '-';  // no upscale model: a plain resize
const stepOpts = (st: EnhanceStep): StepOpts => ({ denoise: st.denoise ?? '', add: st.add ?? '', scale: st.scale != null ? String(st.scale) : undefined,
  upscaler: st.upscaler && (st.upscaler === PLAIN || st.upscalers?.includes(st.upscaler)) ? st.upscaler : st.upscalers?.[0] ?? null, detector: st.detectors?.[0] ?? null });

/** Scale and upscale model: Upscale's own fields, and Textures' (which also has the rest). */
function Upscaling({ st, o, set, size, prefix }: { st: EnhanceStep; o: StepOpts; set: (o: StepOpts) => void; size: [number, number]; prefix: string }) {
  const scaled = (k: number) => `${k}×` + (size[0] ? ` · ${Math.round(size[0] * k / 8) * 8}×${Math.round(size[1] * k / 8) * 8}` : '');
  return <>
    <FormRow label={`${prefix}Scale`}><Dropdown value={o.scale ?? null} onChange={v => set({ ...o, scale: v })}
      data={(st.scales || []).map(k => ({ value: String(k), label: scaled(k) }))} aria-label={`${prefix}Scale`} /></FormRow>
    {o.scale !== '1' && <FormRow label={`${prefix}Upscale model`}>{st.upscalers?.length
      ? <ComfySelect value={o.upscaler ?? null} onChange={v => set({ ...o, upscaler: v })} aria-label={`${prefix}Upscale model`}
        data={[{ value: PLAIN, label: 'Plain resize' }, ...st.upscalers.map(f => ({ value: f, label: f }))]} />
      : <Text size="sm" c="dimmed">Plain resize</Text>}</FormRow>}
  </>;
}

/** One step's fields; in All, each labelled with its step. */
function StepFields({ st, o, set, size, prefix }: { st: EnhanceStep; o: StepOpts; set: (o: StepOpts) => void; size: [number, number]; prefix: string }) {
  if (st.step === 'upscale') return <Upscaling st={st} o={o} set={set} size={size} prefix={prefix} />;
  return <>
    <FormRow label={`${prefix}Denoise`}><NumberField kind="denoise" value={o.denoise} onChange={v => set({ ...o, denoise: v })} aria-label={`${prefix}Denoise`} /></FormRow>
    {st.step === 'textures' && <Upscaling st={st} o={o} set={set} size={size} prefix={prefix} />}
    {DETAIL.includes(st.step) && (st.detectors?.length || 0) > 1 && <FormRow label={`${prefix}Detector`}>
      <ComfySelect value={o.detector ?? null} onChange={v => set({ ...o, detector: v })} data={st.detectors!} aria-label={`${prefix}Detector`} /></FormRow>}
    <FormRow label={`${prefix}Add to prompt`}><TextField value={o.add} onChange={v => set({ ...o, add: v })} placeholder="words" aria-label={`${prefix}Add to prompt`} /></FormRow>
  </>;
}

const OWN = "Each image's own";
const withLoras = ({ loras }: EnhanceInfo) => loras.map(l => `${shortName(l.name)} ×${l.strength}`).join(' · ');

type Draft = { scope: Scope; opts: Record<string, StepOpts>; model: EnhanceInfo['model']; sampling: { sampler_name: string; scheduler: string; steps: number | string; cfg: number | string };
  upscale: boolean; up: StepOpts | null; seed: number | string; keep: boolean };

function Form({ req, t, onClose }: { req: EnhanceRequest; t: EnhanceInfo; onClose: () => void }) {
  const [had, saveDraft] = useDraft<Draft>();  // as it was before the page was read again
  const total = useGalleryPage(p => p.total);
  const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [];
  const options = scopes(sel.length, total, ui().tab === 'gallery');
  const [scope, setScope] = useState<Scope>(had?.scope ?? (sel.length ? 'sel' : 'one'));
  const [start] = useState(() => ({ opts: Object.fromEntries(t.steps.map(st => [st.step, stepOpts(st)])) as Record<string, StepOpts>, model: t.model,
    sampling: { sampler_name: t.sampling.sampler_name ?? '', scheduler: t.sampling.scheduler ?? '', steps: (t.sampling.steps ?? '') as number | string, cfg: (t.sampling.cfg ?? '') as number | string },
    upscale: ui().enhUpscale, up: t.upscale ? stepOpts(t.upscale) : null as StepOpts | null, seed: (t.seed ?? '') as number | string, keep: ui().enhKeep }));
  const [opts, setOpts] = useState(had?.opts ?? start.opts);
  const [model, setModel] = useState(had ? had.model : start.model);
  // the sampling: each one set, or left empty for each image's own
  const [sampling, setSampling] = useState(had?.sampling ?? start.sampling);
  // Upscale and Keep the originals open as last chosen: a person has their way, and is not asked each time
  const [upscale, setUpscaleNow] = useState(had?.upscale ?? start.upscale), [up, setUp] = useState(had ? had.up : start.up);
  const [seed, setSeed] = useState(had?.seed ?? start.seed), [sending, setSending] = useState(false), [error, setError] = useState<string | null>(null);
  const [keep, setKeepNow] = useState(had?.keep ?? start.keep);  // the original stays in the gallery too (the result's artifact either way)
  const setUpscale = (v: boolean) => { setUpscaleNow(v); ui().set({ enhUpscale: v }); }, setKeep = (v: boolean) => { setKeepNow(v); ui().set({ enhKeep: v }); };
  const n = options.find(o => o[0] === scope)?.[2] ?? 1;
  // changed here and not queued: closing the window asks first
  const now = { opts, model, sampling, upscale, up, seed, keep }, dirty = JSON.stringify(now) !== JSON.stringify(start);
  useDirty(!sending && dirty);
  useEffect(() => { saveDraft(dirty || had ? { scope, ...now } : undefined); }, [JSON.stringify(now), scope, dirty]);  // eslint-disable-line react-hooks/exhaustive-deps
  // left as it is: each image's own, or, for one image, what that image has
  const it = req.it, one = scope === 'one';
  const own = (v: unknown) => one ? (v == null || v === '' ? "The image's own" : `The image's own: ${typeof v === 'number' ? num(v) : v}`) : OWN;
  // the sampling's fields, by the setting each one is (More settings holds those the user keeps there)
  const inMore = useInMore();
  const fields: [string, React.ReactNode, boolean][] = [
    ['sampler', <FormRow key="sampler" label="Sampler"><ComfySelect value={sampling.sampler_name} onChange={v => setSampling({ ...sampling, sampler_name: v ?? '' })} auto={own(it.sampler)} data={t.samplers} aria-label="Sampler" /></FormRow>,
      sampling.sampler_name !== (t.sampling.sampler_name ?? '')],
    ['scheduler', <FormRow key="scheduler" label="Scheduler"><ComfySelect value={sampling.scheduler} onChange={v => setSampling({ ...sampling, scheduler: v ?? '' })} auto={own(it.scheduler)} data={t.schedulers} aria-label="Scheduler" /></FormRow>,
      sampling.scheduler !== (t.sampling.scheduler ?? '')],
    ['steps', <FormRow key="steps" label="Steps"><NumberField kind="steps" value={sampling.steps} onChange={v => setSampling({ ...sampling, steps: v })} placeholder={own(it.steps)} aria-label="Steps" /></FormRow>,
      String(sampling.steps) !== String(t.sampling.steps ?? '')],
    ['cfg', <FormRow key="cfg" label="CFG"><NumberField kind="cfg" value={sampling.cfg} onChange={v => setSampling({ ...sampling, cfg: v })} placeholder={own(it.cfg)} aria-label="CFG" /></FormRow>,
      String(sampling.cfg) !== String(t.sampling.cfg ?? '')],
  ];
  // the settings as they are sent
  const key = JSON.stringify([opts, model, sampling, upscale, up]);
  const settings = useMemo(() => {
    const sent = (o: StepOpts) => ({ ...o, denoise: Number(o.denoise) || null, scale: Number(o.scale) || null });
    const num = (v: number | string) => v === '' || v == null ? null : Number(v);
    return { model, upscale: upscale && !!up, steps: Object.fromEntries([...Object.entries(opts).map(([k, o]) => [k, sent(o)]), ...(upscale && up ? [['upscale', sent(up)]] : [])]),
      sampling: { sampler_name: sampling.sampler_name || null, scheduler: sampling.scheduler || null, steps: num(sampling.steps), cfg: num(sampling.cfg) } };
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps
  // what a job of these asks of the machine
  const asked = useMemo(() => ({ ...settings, image_ids: [it.id], kind: t.kind }), [settings, it.id, t.kind]);
  const { plan } = usePlanned(asked, blocked(t), (body, signal) => ok(client.POST('/api/enhance/plan', { body, signal })));
  const send = async (front: boolean) => {
    if (sending || blocked(t)) return;
    setSending(true); setError(null);
    try {
      const ids = await scopeIds(scope, req.it.id, sel);
      if (await submit(t, ids, { ...settings, seed: ids.length === 1 && seed !== '' ? Number(seed) : null, keep_original: keep }, front)) onClose();
    } catch (e) { setError(errorText(e)); }
    finally { setSending(false); }
  };
  return <>
    <DialogBody><DialogLayout aside={<Thumb src={t.thumb} />}>
      <FormGrid>
        <TaskNotices engine={t.comfy} problem={t.problem} missing={t.missing} blocking={blocked(t)}
          onFilesChanged={() => void queryClient.invalidateQueries({ queryKey: [K.enhance] })} />
        {options.length > 1 && <FormRow full><ScopePicker value={scope} onChange={setScope} options={options} /></FormRow>}
        <FormRow label="Model">
          <ComfySelect value={model} onChange={setModel} auto={own(it.model_alias || it.model)} data={t.models} aria-label="Model" />
          {model && withLoras(t) && <Hint>{withLoras(t)}</Hint>}
        </FormRow>
        {fields.filter(([k]) => !inMore(k)).map(([, f]) => f)}
        <FormRow full><MoreSettings changed={fields.filter(([k, , c]) => inMore(k) && c).length}>
          {fields.filter(([k]) => inMore(k)).map(([, f]) => f)}</MoreSettings></FormRow>
        {t.steps.map(st => <StepFields key={st.step} st={st} o={opts[st.step]} set={o => setOpts({ ...opts, [st.step]: o })} size={[t.size[0], t.size[1]]}
          prefix={t.steps.length > 1 ? `${st.label}: ` : ''} />)}
        {t.upscale && up && <>
          <FormRow label="Upscale"><Toggle checked={upscale} label="Upscale" onChange={setUpscale} /></FormRow>
          {upscale && <Upscaling st={t.upscale} o={up} set={setUp} size={[t.size[0], t.size[1]]} prefix="" />}
        </>}
        <FormRow label="Seed">{scope === 'one' ? <NumberField kind="seed" value={seed} onChange={setSeed} /> : <Text size="sm" c="dimmed">Each image's own</Text>}</FormRow>
        <KeepOriginal value={keep} onChange={setKeep} />
      </FormGrid>
    </DialogLayout></DialogBody>
    <QueueFooter label={n > 1 ? `Queue ${n}` : 'Queue'} busy={sending} onQueue={send} onClose={onClose}
      why={whyBlocked({ engine: t.comfy.ok, problem: t.problem, missing: t.missing.filter(m => !m.optional).length })}
      status={error ? <span className="bad">{error}</span>
        : plan?.memory ? <MemoryNote note={plan.memory} can={f => f === model} onUse={use => setModel(Object.values(use)[0])} /> : n > 1 ? <small>Finished images are skipped</small> : ''} />
  </>;
}

const windows = openedWindows<EnhanceRequest>('enhance');

/** Closes the Enhance window shown (a failure inside it: its report's Close). */
export const closeEnhance = windows.closeShown;

export function Enhance() {
  const req = useSession(x => x.enhance), set = useSession(x => x.set);
  return <OpenedWindows of={windows} title="Enhance" req={req} clear={() => set({ enhance: null })}>
    {(it, done) => <EnhanceWindow req={it} close={done} />}
  </OpenedWindows>;
}

/** One Enhance request: its window, or (Ctrl or Shift+click) queued at once without one. */
function EnhanceWindow({ req, close }: { req: EnhanceRequest; close: () => void }) {
  const { data: t, error } = useEnhanceInfo(req.kind, req.it.id);
  // Ctrl or Shift+click in the menu: straight away with the defaults, unless something is missing
  const [direct, setDirect] = useState<boolean | null>(null);
  const handled = useRef<EnhanceRequest | null>(null);
  useEffect(() => {
    if (error && !t) { toastError(error); close(); return; }  // (read again and refused, the server busy: the window stays as it is)
    if (!t || handled.current === req) return;
    handled.current = req;
    if (req.now && !blocked(t) && !t.missing.length) {
      setDirect(true);
      const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [req.it.id];
      submit(t, sel, {}, req.now === 'top').catch(toastError).finally(close);
    } else setDirect(false);
  }, [req, t, error]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Dialog opened={!!t && direct === false} onClose={close} size={620} title={t ? `Enhance · ${t.label}` : 'Enhance'} flush>
    {t && direct === false && <Form req={req} t={t} onClose={close} />}
  </Dialog>;
}
