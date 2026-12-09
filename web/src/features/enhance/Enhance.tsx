// The Enhance window: a light second pass over images (Face: FaceDetailer; Textures: upscale and low denoise;
// All: one after the other) for one image, the selection, or everything shown. Ctrl+click in the menu queues at once (Shift+click: at
// the top), unless ComfyUI lacks something: then the window opens to say what, with links.
import { useEffect, useRef, useState } from 'react';
import { Text } from '@mantine/core';
import { client, errorText, ok } from '../../api/client';
import { refresh, useEnhanceInfo } from '../../api/queries';
import type { EnhanceInfo, EnhanceStep } from '../../api/types';
import { shortName } from '../../lib/format';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import { autoOpenPreview, useSession, type EnhanceRequest } from '../../store/session';
import { ui } from '../../store/ui';
import {
  ComfySelect, Dialog, DialogBody, DialogLayout, Dropdown, FormGrid, FormRow, Hint, MissingNotice, Notice, NumberField, QueueFooter, ScopePicker, TextField, Thumb,
  toast, toastError,
} from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';

const blocked = (t: EnhanceInfo) => !t.comfy.ok || !!t.problem || t.missing.some(m => !m.optional);

async function submit(t: EnhanceInfo, ids: number[], body: Record<string, unknown>, front: boolean): Promise<boolean> {
  const r = await ok(client.POST('/api/enhance', { body: { image_ids: ids, kind: t.kind, front, ...body } }));
  if (r.error && !r.sent) throw new Error(r.error);
  const skip = [r.exists && `${r.exists} done`, r.queued && `${r.queued} queued`, r.failed && `${r.failed} failed`].filter(Boolean);
  toast(`${t.label}: queued ${r.sent}${front ? ' at the top' : ''}${skip.length ? ` · skipped ${skip.join(', ')}` : ''}`
    + (r.reasons.length ? ` (${r.reasons.join('; ')})` : '') + (r.error ? `. Stopped: ${r.error}` : ''));
  if (r.sent) { autoOpenPreview(); refresh.queue(); }
  return r.sent > 0;
}

type StepOpts = { denoise: number | string; add: string; scale?: string; upscaler?: string | null; detector?: string | null };
const stepOpts = (st: EnhanceStep): StepOpts => ({ denoise: st.denoise, add: st.add, scale: st.scale != null ? String(st.scale) : undefined,
  upscaler: st.upscalers?.[0] ?? null, detector: st.detectors?.[0] ?? null });

/** One step's fields; in All, each labelled with its step. */
function StepFields({ st, o, set, size, prefix }: { st: EnhanceStep; o: StepOpts; set: (o: StepOpts) => void; size: [number, number]; prefix: string }) {
  const scaled = (k: number) => `${k}×` + (size[0] ? ` · ${Math.round(size[0] * k / 8) * 8}×${Math.round(size[1] * k / 8) * 8}` : '');
  return <>
    <FormRow label={`${prefix}Denoise`}><NumberField kind="denoise" value={o.denoise} onChange={v => set({ ...o, denoise: v })} /></FormRow>
    {st.step === 'textures' && <>
      <FormRow label={`${prefix}Scale`}><Dropdown value={o.scale ?? null} onChange={v => set({ ...o, scale: v })}
        data={(st.scales || []).map(k => ({ value: String(k), label: scaled(k) }))} /></FormRow>
      {o.scale !== '1' && <FormRow label={`${prefix}Upscaler`}>{st.upscalers?.length
        ? <Dropdown value={o.upscaler ?? null} onChange={v => set({ ...o, upscaler: v })} data={st.upscalers} />
        : <Text size="sm" c="dimmed">Plain resize</Text>}</FormRow>}
    </>}
    {st.step === 'face' && (st.detectors?.length || 0) > 1 && <FormRow label={`${prefix}Detector`}>
      <Dropdown value={o.detector ?? null} onChange={v => set({ ...o, detector: v })} data={st.detectors!} /></FormRow>}
    <FormRow label={`${prefix}Add to prompt`}><TextField value={o.add} onChange={v => set({ ...o, add: v })} placeholder="words" /></FormRow>
  </>;
}

const OWN = "Each image's own";
const sampled = ({ loras, sampling: x }: EnhanceInfo) =>
  [...loras.map(l => `${shortName(l.name)} ×${l.strength}`), x.sampler_name, x.scheduler, `${x.steps} steps`, `CFG ${x.cfg}`].join(' · ');

function Form({ req, t, onClose }: { req: EnhanceRequest; t: EnhanceInfo; onClose: () => void }) {
  const total = useGalleryPage(p => p.total);
  const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [];
  const options = scopes(sel.length, total, ui().tab === 'gallery');
  const [scope, setScope] = useState<Scope>(sel.length ? 'sel' : 'one');
  const [opts, setOpts] = useState<Record<string, StepOpts>>(() => Object.fromEntries(t.steps.map(st => [st.step, stepOpts(st)])));
  const [model, setModel] = useState(t.model);
  const [seed, setSeed] = useState<number | string>(t.seed ?? ''), [sending, setSending] = useState(false), [error, setError] = useState<string | null>(null);
  const n = options.find(o => o[0] === scope)?.[2] ?? 1;
  const send = async (front: boolean) => {
    if (sending || blocked(t)) return;
    setSending(true); setError(null);
    try {
      const ids = await scopeIds(scope, req.it.id, sel);
      const steps = Object.fromEntries(Object.entries(opts).map(([k, o]) => [k, { ...o, denoise: Number(o.denoise) || null, scale: Number(o.scale) || null }]));
      if (await submit(t, ids, { steps, model, seed: ids.length === 1 && seed !== '' ? Number(seed) : null }, front)) onClose();
    } catch (e) { setError(errorText(e)); }
    finally { setSending(false); }
  };
  return <>
    <DialogBody><DialogLayout aside={<Thumb src={t.thumb} />}>
      <FormGrid>
        {!t.comfy.ok && <FormRow full><Notice>{t.comfy.error}</Notice></FormRow>}
        {t.problem && <FormRow full><Notice>{t.problem}</Notice></FormRow>}
        {t.missing.length > 0 && <FormRow full><MissingNotice items={t.missing} blocking={blocked(t)} /></FormRow>}
        {options.length > 1 && <FormRow full><ScopePicker value={scope} onChange={setScope} options={options} /></FormRow>}
        <FormRow label="Model">
          <ComfySelect value={model} onChange={setModel} auto={OWN} data={t.models} />
          <Hint>{model ? sampled(t) : "Uses the image's LoRAs and sampler"}</Hint>
        </FormRow>
        {t.steps.map(st => <StepFields key={st.step} st={st} o={opts[st.step]} set={o => setOpts({ ...opts, [st.step]: o })} size={[t.size[0], t.size[1]]}
          prefix={t.steps.length > 1 ? `${st.label}: ` : ''} />)}
        <FormRow label="Seed">{scope === 'one' ? <NumberField kind="seed" value={seed} onChange={setSeed} /> : <Text size="sm" c="dimmed">Each image's own</Text>}</FormRow>
      </FormGrid>
    </DialogLayout></DialogBody>
    <QueueFooter label={n > 1 ? `Queue ${n}` : 'Queue'} disabled={blocked(t) || sending} onQueue={send} onClose={onClose}
      status={blocked(t) ? 'ComfyUI is missing files this job needs.' : error ? <span className="bad">{error}</span> : n > 1 ? <small>Finished images are skipped</small> : ''} />
  </>;
}

export function Enhance() {
  const req = useSession(x => x.enhance), set = useSession(x => x.set);
  const { data: t, error } = useEnhanceInfo(req?.kind ?? null, req?.it.id ?? null);
  const close = () => set({ enhance: null });
  // Ctrl or Shift+click in the menu: straight away with the defaults, unless something is missing
  const [direct, setDirect] = useState<boolean | null>(null);
  const handled = useRef<EnhanceRequest | null>(null);
  useEffect(() => {
    if (!req) { setDirect(null); handled.current = null; return; }
    if (error) { toastError(error); close(); return; }
    if (!t || handled.current === req) return;
    handled.current = req;
    if (req.now && !blocked(t) && !t.missing.length) {
      setDirect(true);
      const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [req.it.id];
      submit(t, sel, {}, req.now === 'top').catch(toastError).finally(close);
    } else setDirect(false);
  }, [req, t, error]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Dialog opened={!!req && !!t && direct === false} onClose={close} size={620} title={t ? `Enhance · ${t.label}` : 'Enhance'} flush>
    {req && t && direct === false && <Form req={req} t={t} onClose={close} />}
  </Dialog>;
}
