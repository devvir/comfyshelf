// The Enhance window: a light second pass over images (Face: FaceDetailer; Textures: upscale and low denoise;
// All: one after the other) for one image, the selection, or everything shown. Ctrl+click in the menu queues at once (Shift+click: at
// the top), unless ComfyUI lacks something: then the window opens to say what, with links.
import { useEffect, useRef, useState } from 'react';
import { Alert, Anchor, Button, Image, List, Modal, NumberInput, Select, Text, TextInput, Tooltip } from '@mantine/core';
import { errorText, post } from '../../api/client';
import { refresh, useEnhanceInfo } from '../../api/queries';
import type { EnhanceInfo, EnhanceResult, EnhanceStep } from '../../api/types';
import { shortName } from '../../lib/format';
import { autoOpenPreview, useSession, type EnhanceRequest } from '../../store/session';
import { ui } from '../../store/ui';
import { toast, toastError } from '../../components/notify';
import { ScopePicker, scopeIds, scopes, type Scope } from '../../components/Scope';
import { useGalleryPage } from '../gallery/useGallery';
import s from './Enhance.module.css';
import { SearchSelect } from '../../components/SearchSelect';

const blocked = (t: EnhanceInfo) => !t.comfy.ok || !!t.problem || t.missing.some(m => !m.optional);

async function submit(t: EnhanceInfo, ids: number[], body: Record<string, unknown>, front: boolean): Promise<boolean> {
  const r = await post<EnhanceResult>('/api/enhance', { image_ids: ids, kind: t.kind, front, ...body });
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
    <label className={s.lbl}>{prefix}Denoise</label><NumberInput step={0.05} min={0.05} max={1} decimalScale={2} value={o.denoise} onChange={v => set({ ...o, denoise: v })} />
    {st.step === 'textures' && <>
      <label className={s.lbl}>{prefix}Scale</label><Select value={o.scale} onChange={v => v && set({ ...o, scale: v })} allowDeselect={false}
        data={(st.scales || []).map(k => ({ value: String(k), label: scaled(k) }))} />
      {o.scale !== '1' && <><label className={s.lbl}>{prefix}Upscaler</label>{st.upscalers?.length ? <Select value={o.upscaler} onChange={v => set({ ...o, upscaler: v })} allowDeselect={false} data={st.upscalers} />
        : <Text size="sm" c="dimmed">none: plain resize</Text>}</>}
    </>}
    {st.step === 'face' && (st.detectors?.length || 0) > 1 && <><label className={s.lbl}>{prefix}Detector</label>
      <Select value={o.detector} onChange={v => set({ ...o, detector: v })} allowDeselect={false} data={st.detectors!} /></>}
    <label className={s.lbl}>{prefix}Add to prompt</label><TextInput value={o.add} onChange={e => set({ ...o, add: e.currentTarget.value })} placeholder="words" autoComplete="off" />
  </>;
}

const OWN = "Each image's own";
const sampled = ({ loras, sampling: x }: EnhanceInfo) =>
  [...loras.map(l => `${shortName(l.name)} ×${l.strength}`), x.sampler_name, x.scheduler, `${x.steps} steps`, `CFG ${x.cfg}`].join(' · ');

function Form({ req, t }: { req: EnhanceRequest; t: EnhanceInfo }) {
  const set = useSession(x => x.set);
  const total = useGalleryPage(p => p.total);
  const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [];
  const options = scopes(sel.length, total, ui().tab === 'gallery');
  const [scope, setScope] = useState<Scope>(sel.length ? 'sel' : 'one');
  const [opts, setOpts] = useState<Record<string, StepOpts>>(() => Object.fromEntries(t.steps.map(st => [st.step, stepOpts(st)])));
  const [model, setModel] = useState(t.model || OWN);
  const [seed, setSeed] = useState<number | string>(t.seed ?? ''), [sending, setSending] = useState(false), [error, setError] = useState<string | null>(null);
  const n = (options.find(o => o[0] === scope) || [, , 1])[2];
  const send = async (front: boolean) => {
    if (sending || blocked(t)) return;
    setSending(true); setError(null);
    try {
      const ids = await scopeIds(scope, req.it.id, sel);
      const steps = Object.fromEntries(Object.entries(opts).map(([k, o]) => [k, { ...o, denoise: Number(o.denoise) || null, scale: Number(o.scale) || null }]));
      const ok = await submit(t, ids, { steps, model: model === OWN ? '' : model, seed: ids.length === 1 && seed !== '' ? Number(seed) : null }, front);
      if (ok) set({ enhance: null });
    } catch (e) { setError(errorText(e)); }
    finally { setSending(false); }
  };
  return <div onKeyDown={e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); send(e.shiftKey); } }}>
    <div className={s.body}>
      <Image src={t.thumb} w={96} radius="md" alt="" />
      <div className={s.form}>
        {!t.comfy.ok && <Alert color="red" className={s.full}>{t.comfy.error}</Alert>}
        {t.problem && <Alert color="red" className={s.full}>{t.problem}</Alert>}
        {t.missing.length > 0 && <Alert color={blocked(t) ? 'red' : 'yellow'} className={s.full} title={blocked(t) ? 'ComfyUI needs' : 'Optional'}>
          <List size="sm">{t.missing.map(m => <List.Item key={m.name}><Anchor href={m.url} target="_blank" rel="noopener" c="sky.4">{m.name}</Anchor> → {m.where}{m.optional ? ` (${m.optional})` : ''}</List.Item>)}</List>
          <Text size="xs" c="dimmed" mt={4}>Restart ComfyUI after installing</Text>
        </Alert>}
        {options.length > 1 && <div className={s.full}><ScopePicker value={scope} onChange={setScope} options={options} /></div>}
        <label className={s.lbl}>Model</label><div>
          <SearchSelect value={model} onChange={v => v && setModel(v)} allowDeselect={false}
            data={[OWN, ...new Set([...t.models, ...(t.model ? [t.model] : [])])]} />
          <Text size="xs" c="dimmed" mt={2}>{model === OWN ? "Its LoRAs and sampling" : sampled(t)}</Text></div>
        {t.steps.map(st => <StepFields key={st.step} st={st} o={opts[st.step]} set={o => setOpts({ ...opts, [st.step]: o })} size={t.size}
          prefix={t.steps.length > 1 ? `${st.label}: ` : ''} />)}
        <label className={s.lbl}>Seed</label>{scope === 'one' ? <NumberInput min={0} value={seed} onChange={setSeed} /> : <Text size="sm" c="dimmed">each image's own</Text>}
      </div>
    </div>
    <footer className={s.foot}>
      <div className={s.plan}>{blocked(t) ? "Can't queue this yet" : error ? <span className="bad">{error}</span> : n > 1 ? <small className="muted">Done ones are skipped</small> : ''}</div>
      <Button onClick={() => set({ enhance: null })}>Close</Button>
      <Tooltip label="Shift+click: queue at the top · Ctrl+Enter, Shift+Enter">
        <Button variant="filled" miw={110} data-autofocus disabled={blocked(t) || sending} onClick={e => send(e.shiftKey)}>{n > 1 ? `Queue ${n}` : 'Queue'}</Button>
      </Tooltip>
    </footer>
  </div>;
}

export function Enhance() {
  const req = useSession(x => x.enhance), set = useSession(x => x.set);
  const { data: t, error } = useEnhanceInfo(req?.kind ?? null, req?.it.id ?? null);
  // Ctrl or Shift+click in the menu: straight away with the defaults, unless something is missing
  const [direct, setDirect] = useState<boolean | null>(null);
  const handled = useRef<EnhanceRequest | null>(null);
  useEffect(() => {
    if (!req) { setDirect(null); handled.current = null; return; }
    if (error) { toastError(error); set({ enhance: null }); return; }
    if (!t || handled.current === req) return;
    handled.current = req;
    if (req.now && !blocked(t) && !t.missing.length) {
      setDirect(true);
      const sel = req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [req.it.id];
      submit(t, sel, {}, req.now === 'top').catch(toastError).finally(() => set({ enhance: null }));
    } else setDirect(false);
  }, [req, t, error]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Modal opened={!!req && !!t && direct === false} onClose={() => set({ enhance: null })} size={620} title={t ? `Enhance · ${t.label}` : 'Enhance'}>
    {req && t && direct === false && <Form req={req} t={t} />}
  </Modal>;
}
