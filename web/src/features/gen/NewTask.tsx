// The New task window: from an image (or several), a prompt's newest image, or a ComfyUI task. Model,
// workflow, prompt, size, settings, LoRAs and seeds; the plan (what is new) as you go; Queue sends it.
// Ctrl+Enter queues at the end, Shift+Enter (or Shift+click) at the top; the window stays open for the next.
import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ActionIcon, Alert, Anchor, Button, Checkbox, Group, Image, Modal, NumberInput, Radio, SegmentedControl, Select, Stack, Text, Textarea, TextInput, Tooltip,
} from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { errorText, post, put } from '../../api/client';
import { refresh, useGenTemplate, usePref, useWorkflowFiles } from '../../api/queries';
import type { GenPlan, GenResult, GenTemplate } from '../../api/types';
import { autoOpenPreview, useSession, type GenSource } from '../../store/session';
import { ui } from '../../store/ui';
import { GhostButton } from '../../components/GhostButton';
import { Icon } from '../../components/Icon';
import { showMenuAt } from '../../components/ContextMenu';
import { toast, toastError } from '../../components/notify';
import { ScopePicker, scopeIds, scopes, type Scope } from '../../components/Scope';
import { useGalleryPage } from '../gallery/useGallery';
import { usePreviewUrl } from '../preview/LivePreview';
import s from './NewTask.module.css';
import { SearchSelect } from '../../components/SearchSelect';

type Seeds = { mode: 'same' | 'random' | 'list'; count: number; spec: string };
interface Form {
  prompt: { positive: string; g: string; l: string; negative: string };
  size: [number, number];
  settings: Record<string, any>;  // batch: only the ones set for all
  loras: Record<string, boolean>; // batch: only the ones switched for all
  seeds: Seeds;
}
const wfLabel = (w: { name: string; error: string | null }) => w.name === 'own' ? "This image's" : w.name.startsWith('file:') ? w.name.slice(5).replace(/^.*\//, '') + ' (file)'
  : w.name + (w.error ? ` (${w.error})` : '');

function formFrom(t: GenTemplate, seeds: Seeds): Form {
  return { prompt: { positive: t.prompt.positive, g: t.prompt.g, l: t.prompt.l, negative: t.prompt.negative }, size: [...t.size],
    settings: Object.fromEntries(t.settings.map(x => [x.key, x.value])), loras: Object.fromEntries(t.loras.map(l => [l.key, l.on])), seeds };
}

/** What you changed by hand stays, whatever the model or workflow; within a family, another model also keeps the
 * LoRA switches and settings as they are. The rest comes from the new model and workflow (their own size, steps...). */
function carry(t: GenTemplate, was: Form, wasFamily: string, byModel: boolean, touched: Set<string>): Form {
  const kin = wasFamily === t.family, mine = (k: string) => touched.has(k), f = formFrom(t, was.seeds);
  for (const l of t.loras) if (l.key in was.loras && (kin || mine('lora:' + l.key)) && (l.file || !was.loras[l.key])) f.loras[l.key] = was.loras[l.key];
  for (const x of t.settings) {
    const v = was.settings[x.key];
    if (!((kin && byModel) || mine('set:' + x.key)) || v === undefined || Number.isNaN(v)) continue;
    if (x.type !== 'select' || (x.options || []).includes(v)) f.settings[x.key] = v;
  }
  if (mine('size') && t.resizable && was.size.every(n => n > 0)) f.size = was.size;
  if (t.prompt.editable) {  // the typed prompt, into the new workflow's shape (one text, or G and L)
    const p = was.prompt, text = mine('prompt:gl') ? (p.g === p.l || !p.l ? p.g : `${p.g}, ${p.l}`) : p.positive;
    f.prompt = { positive: text, g: mine('prompt:gl') ? p.g : text, l: mine('prompt:gl') ? p.l : text, negative: p.negative };
  }
  return f;
}

function PlanLine({ plan, error, checking }: { plan: GenPlan | null; error: string | null; checking: boolean }) {
  if (error) return <div className={s.plan}><div className="bad" title={error}>{error}</div></div>;
  if (checking || !plan) return <div className={s.plan}><div>{checking ? 'checking…' : ''}</div></div>;
  const parts = [`${plan.send} new job${plan.send === 1 ? '' : 's'}`];
  if (plan.exist) parts.push(`${plan.exist} already exist${plan.exist === 1 ? 's' : ''}`);
  if (plan.queued) parts.push(`${plan.queued} already queued`);
  if (plan.failed) parts.push(`${plan.failed} can't`);
  const more = plan.reasons?.length ? plan.reasons.join('; ') : plan.seeds.length ? `seeds ${plan.seeds.join(', ')}` : '';
  return <div className={s.plan}><div><b>{parts[0]}</b>{parts.slice(1).map(p => ` · ${p}`)}</div><small title={more}>{more}</small></div>;
}

const OWN = '__own';

function Window({ src, closer }: { src: GenSource; closer: React.MutableRefObject<() => void> }) {
  const set = useSession(x => x.set);
  const randomDefault = usePref<number>('gen_random_count') ?? 10, rangeDefault = usePref<string>('gen_range') ?? '1-100';
  const total = useGalleryPage(p => p.total), inGallery = ui().tab === 'gallery';
  const sel = src.images || [];
  const options = src.image != null && !src.task ? scopes(sel.length, total, inGallery) : [];
  const [scope, setScope] = useState<Scope>(sel.length > 1 ? 'sel' : 'one');
  const jobs = (src.tasks?.length || 0) > 1 ? src.tasks! : null;  // jobs selected in the Queue tab
  const batch = scope !== 'one' || !!jobs;

  const [pick, setPick] = useState({ model: '', workflow: '', shelfFirst: false, by: null as null | 'model' | 'workflow' });
  const params = useMemo(() => ({ image: src.image, prompt: src.prompt, task: src.task, model: pick.model, workflow: pick.workflow, shelf_first: pick.shelfFirst }), [src, pick]);
  const tq = useGenTemplate(params);
  const t = tq.data && !tq.isPlaceholderData ? tq.data : null;  // the template for the current pick
  const shown = tq.data;                                         // what the window shows (the previous one while the next loads)

  const [form, setForm] = useState<Form | null>(null);
  const base = useRef<Form | null>(null), baseT = useRef<GenTemplate | null>(null), family = useRef('');
  const touched = useRef(new Set<string>()), seedPicked = useRef(false);
  const [batchModel, setBatchModel] = useState(false);  // batch: one model for all (else each image's own)

  // a template arrived: the first one fills the window; the next ones (another model or workflow) keep what you set
  useEffect(() => {
    if (!t) return;
    if (!base.current) {
      const f = formFrom(t, { mode: 'random', count: randomDefault, spec: rangeDefault });
      base.current = f; baseT.current = t; setForm(f);
    } else setForm(f => f && carry(t, f, family.current, pick.by === 'model', touched.current));
    family.current = t.family;
  }, [t]);  // eslint-disable-line react-hooks/exhaustive-deps

  // the request as it stands
  const req = useMemo(() => {
    if (!t || !form) return null;
    const seeds = t.seedable ? form.seeds : { mode: 'same' as const, count: 1, spec: '' };
    const p = t.prompt;
    if (batch) return {
      model: batchModel ? t.model : null, workflow: batchModel ? t.workflow : null,
      settings: Object.fromEntries(Object.entries(form.settings).filter(([k, v]) => touched.current.has('set:' + k) && v !== '' && v != null)),
      loras: Object.fromEntries(Object.entries(form.loras).filter(([k]) => touched.current.has('lora:' + k))),
      seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count,
    };
    return {
      image_id: t.image_id, task_id: t.task_id, model: t.model, workflow: t.workflow,
      prompt: p.editable ? (p.kind === 'gl' ? { g: form.prompt.g, l: form.prompt.l, negative: form.prompt.negative } : { positive: form.prompt.positive, negative: form.prompt.negative }) : null,
      size: t.resizable ? form.size : null, settings: form.settings, loras: form.loras,
      seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count,
    };
  }, [t, form, batch, batchModel]);

  // anything changed from the image: "this same seed" is for comparing. Unchanged, it would be the image itself: other seeds then.
  const changed = useMemo(() => {
    if (!t || !form || !base.current || !baseT.current) return false;
    if (batch) return batchModel || Object.keys((req as any)?.settings || {}).length > 0 || Object.keys((req as any)?.loras || {}).length > 0;
    const b = base.current, bt = baseT.current, p = bt.prompt;
    const promptChanged = t.prompt.editable && (t.prompt.kind === 'gl' ? form.prompt.g !== p.g || form.prompt.l !== p.l : form.prompt.positive !== p.positive)
      || (t.prompt.editable && p.negative_used && form.prompt.negative !== p.negative);
    return t.workflow !== 'own' || t.model !== bt.model || !!promptChanged || (t.resizable && (form.size[0] !== b.size[0] || form.size[1] !== b.size[1]))
      || bt.settings.some(x => form.settings[x.key] !== x.value) || bt.loras.some(l => l.key in form.loras && form.loras[l.key] !== l.on);
  }, [t, form, batch, batchModel, req]);
  useEffect(() => {
    if (!form || seedPicked.current || !t?.seedable) return;
    const mode = changed ? 'same' : 'random';
    if (form.seeds.mode !== mode) setForm({ ...form, seeds: { ...form.seeds, mode } });
  }, [changed]);  // eslint-disable-line react-hooks/exhaustive-deps

  // the plan, a moment after the last change (Queue stays usable: the server checks again)
  const [ids, setIds] = useState<number[] | null>(src.image != null ? [src.image] : null);
  useEffect(() => {
    let alive = true;
    if (!batch) { setIds(src.image != null ? [src.image] : null); return; }
    scopeIds(scope, src.image!, sel).then(x => { if (alive) setIds(x); }).catch(toastError);
    return () => { alive = false; };
  }, [scope]);  // eslint-disable-line react-hooks/exhaustive-deps
  const body = useMemo(() => req && (jobs ? { ...req, task_ids: jobs } : batch ? ids && { ...req, image_ids: ids } : req), [req, batch, ids, jobs]);
  const [debounced] = useDebouncedValue(body, 300);
  const [plan, setPlan] = useState<GenPlan | null>(null), [planError, setPlanError] = useState<string | null>(null), [nonce, setNonce] = useState(0);
  const blocked = !t || !!t.problem || t.missing.length > 0 || !t.comfy.ok;
  useEffect(() => {
    if (!debounced || blocked) { setPlan(null); return; }
    const ctl = new AbortController();
    setPlanError(null);
    post<GenPlan>('/api/gen/plan', debounced, { signal: ctl.signal }).then(setPlan).catch(e => { if (e.name !== 'AbortError') { setPlan(null); setPlanError(errorText(e)); } });
    return () => ctl.abort();
  }, [debounced, blocked, nonce]);
  const checking = body !== debounced || (!!body && !plan && !planError && !blocked);

  // queueing; pressed while another model loads, it queues that one
  const [sending, setSending] = useState(false);
  const sent = useRef<string | null>(null), pending = useRef<boolean | null>(null);
  const send = async (front: boolean) => {
    if (tq.isFetching) { pending.current = front; return; }
    if (blocked || sending || !body) return;
    setSending(true);
    const key = JSON.stringify(body);
    try {
      const r = await post<GenResult>('/api/gen/submit', { ...body, front });
      if (r.error && !r.sent) throw new Error(r.error);
      sent.current = key;
      const skipped = r.skipped_existing + r.skipped_queued;
      toast(`Queued ${r.sent} job${r.sent === 1 ? '' : 's'}${front ? ' at the top' : ''}${skipped ? `, skipped ${skipped}` : ''}${r.failed ? `, ${r.failed} can't` : ''}${r.error ? `. Stopped early: ${r.error}` : ''}`);
      autoOpenPreview(); refresh.queue();
      setPlan(null); setNonce(n => n + 1);  // what's new now
    } catch (e) { setPlanError(errorText(e)); }
    finally { setSending(false); }
  };
  useEffect(() => { if (!tq.isFetching && pending.current != null) { const f = pending.current; pending.current = null; send(f); } }, [tq.isFetching]);  // eslint-disable-line react-hooks/exhaustive-deps

  // closing by hand: changes made (prompt, model, settings...) would be lost, so ask first
  const close = () => {
    if (changed && sent.current !== JSON.stringify(body) && !confirm('Discard your changes?')) return;
    set({ gen: null });
  };
  closer.current = close;
  // like ComfyUI: Ctrl+Enter queues at the end, Shift+Enter at the top; focus stays where it is (pick the next
  // model, queue again). Esc closes (asking first), unless a list is open.
  const keys = useRef<(e: KeyboardEvent) => void>(() => {});
  keys.current = e => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || e.shiftKey)) { e.preventDefault(); send(e.shiftKey); }
    else if (e.key === 'Escape' && !useSession.getState().alias && ![...document.querySelectorAll('.mantine-Popover-dropdown')].some(x => x.checkVisibility())) { e.preventDefault(); close(); }
  };
  useEffect(() => { const h = (e: KeyboardEvent) => keys.current(e); window.addEventListener('keydown', h); return () => window.removeEventListener('keydown', h); }, []);

  const touch = (k: string) => touched.current.add(k);
  const setF = (f: (x: Form) => Form) => setForm(x => x && f(x));
  const reload = (p: Partial<typeof pick>) => setPick(x => ({ ...x, ...p }));

  if (!shown || !form) return <>
    <Modal.Header><Modal.Title>New task</Modal.Title><Modal.CloseButton onClick={() => set({ gen: null })} /></Modal.Header>
    <Modal.Body>{tq.error ? <Alert color="red">{errorText(tq.error)}</Alert> : <Text c="dimmed">Loading…</Text>}</Modal.Body>
  </>;

  const tt = shown, p = tt.prompt;
  const n = batch ? ids?.length ?? 0 : 1;
  const sub = jobs ? `${jobs.length} jobs` : tt.task_id ? 'from a ComfyUI job' : batch ? `${n} images` : `from image #${tt.image_id}${src.prompt ? ', the newest of this prompt' : ''}`;
  return <div>
    <Modal.Header><Modal.Title>New task <Text span size="sm" c="dimmed" ml={8}>{sub}</Text></Modal.Title><Modal.CloseButton onClick={close} /></Modal.Header>
    <Modal.Body pt="xs">
      <div className={s.body}>
        <Stack gap={6}>
          <Group align="flex-start" gap="sm" wrap="nowrap">
            <ThumbOrPreview src={tt.thumb} />
            <Stack gap={8}>
              {!batch && <Text size="sm">seed {tt.seed ?? '—'}</Text>}
              <ScopePicker value={scope} onChange={setScope} options={options} />
            </Stack>
          </Group>
          {batch ? <Text size="sm" c="dimmed" mt="sm">Each {jobs ? 'job' : 'image'} keeps its own prompt and size.</Text> : !p.editable
            ? <><h4 className={s.h}>Prompt <small className="muted">built from several nodes</small></h4><div className={s.txt}>{p.positive}</div></>
            : <>
              {p.kind === 'gl' ? <>
                <h4 className={s.h}>Prompt G</h4><Textarea autosize minRows={3} maxRows={8} value={form.prompt.g} spellCheck={false} className={s.ta}
                  onChange={e => { const v = e.currentTarget.value; touch('prompt:gl'); setF(f => ({ ...f, prompt: { ...f.prompt, g: v } })); }} />
                <h4 className={s.h}>Prompt L</h4><Textarea autosize minRows={2} maxRows={6} value={form.prompt.l} spellCheck={false} className={s.ta}
                  onChange={e => { const v = e.currentTarget.value; touch('prompt:gl'); setF(f => ({ ...f, prompt: { ...f.prompt, l: v } })); }} />
              </> : <><h4 className={s.h}>Prompt</h4><Textarea autosize minRows={4} maxRows={10} value={form.prompt.positive} spellCheck={false} className={s.ta}
                onChange={e => { const v = e.currentTarget.value; setF(f => ({ ...f, prompt: { ...f.prompt, positive: v, g: v, l: v } })); }} /></>}
              {p.negative_used ? <><h4 className={s.h}>Negative</h4><Textarea autosize minRows={2} maxRows={6} value={form.prompt.negative} spellCheck={false} className={s.ta}
                onChange={e => { const v = e.currentTarget.value; setF(f => ({ ...f, prompt: { ...f.prompt, negative: v } })); }} /></>
                : <h4 className={s.h}>Negative <small className="muted">not used by {tt.family_label}</small></h4>}
            </>}
          {tt.loras.length > 0 && <><h4 className={s.h}>LoRAs</h4>
            {tt.loras.map(l => batch
              ? <Group key={l.key} gap="sm"><SegmentedControl size="xs" value={touched.current.has('lora:' + l.key) ? (form.loras[l.key] ? 'on' : 'off') : 'own'}
                  data={[{ value: 'own', label: 'own' }, { value: 'on', label: 'on', disabled: !l.file }, { value: 'off', label: 'off' }]}
                  onChange={v => { if (v === 'own') touched.current.delete('lora:' + l.key); else touch('lora:' + l.key); setF(f => ({ ...f, loras: { ...f.loras, [l.key]: v === 'on' } })); }} />
                  <Text size="sm" className="mono">{l.label}</Text>{!l.file && <Text size="xs" c="dimmed">not downloaded</Text>}</Group>
              : <Checkbox key={l.key} label={<span className="mono">{l.label} {!l.file && <small className="muted">not downloaded</small>}</span>} checked={!!form.loras[l.key]}
                  disabled={!l.file && !form.loras[l.key]} onChange={e => { const v = e.currentTarget.checked; touch('lora:' + l.key); setF(f => ({ ...f, loras: { ...f.loras, [l.key]: v } })); }} />)}
          </>}
        </Stack>

        <div className={s.form}>
          {!tt.comfy.ok && <Alert color="red" className={s.full}>{tt.comfy.error}</Alert>}
          {tt.problem && <Alert color="red" className={s.full}>{tt.problem}</Alert>}
          {tt.warning && <Alert color="yellow" className={s.full}>{tt.warning}</Alert>}
          {tt.missing.length > 0 && <Alert color="red" className={s.full}>Missing: {tt.missing.map(m => m.file).join(', ')} · <Anchor component="button" c="sky.4"
            onClick={() => { set({ gen: null }); ui().set({ tab: 'workflows' }); }}>Workflows</Anchor></Alert>}
          <label className={s.lbl}>Model</label>
          <SearchSelect value={batch && !batchModel ? OWN : tt.model} allowDeselect={false} maxDropdownHeight={420}
            data={[...(batch ? [{ value: OWN, label: "Each image's own" }] : []),
              ...tt.models.map(g => ({ group: g.label, items: g.files.map(f => ({ value: f.file, label: f.label })) }))]}
            onChange={v => {
              if (v == null) return;
              if (batch && v === OWN) { setBatchModel(false); reload({ model: '', workflow: '', by: 'model' }); return; }
              setBatchModel(true);
              // another model may mean another family and workflow; away from the image's own workflow, stay away
              reload({ model: v, workflow: tt.workflow.startsWith('file:') ? tt.workflow : '', shelfFirst: tt.workflow !== 'own', by: 'model' });
            }} />
          <label className={s.lbl}>Workflow</label>
          <Group gap={4} wrap="nowrap">
            <Select style={{ flex: 1 }} disabled={(batch && !batchModel) || tt.workflows.length < 2} allowDeselect={false}
              value={batch && !batchModel ? 'own' : tt.workflow}
              data={tt.workflows.map(w => ({ value: w.name, label: batch && !batchModel && w.name === 'own' ? "Each image's own" : wfLabel(w), disabled: !!w.error && w.name !== tt.workflow }))}
              onChange={v => v && reload({ model: pick.model || tt.model, workflow: v, shelfFirst: false, by: 'workflow' })} />
            {!batch && <OpenWorkflow onPick={path => reload({ model: pick.model || tt.model, workflow: 'file:' + path, by: 'workflow' })} />}
            {tt.workflow.startsWith('file:') && !tt.problem && <GhostButton title="Copy it into the shelf"
              onClick={async () => { try { const r = await put<{ name: string }>('/api/workflows/shelve', { path: tt.workflow.slice(5), family: tt.family }); toast(`Added to ${tt.family_label}`); refresh.workflows(); reload({ workflow: r.name }); } catch (e) { toastError(e); } }}>
              Add to shelf</GhostButton>}
          </Group>
          {!batch && tt.resizable && <><label className={s.lbl}>Size</label><Group gap={6} wrap="nowrap">
            <NumberInput w={110} step={16} min={64} value={form.size[0]} onChange={v => { touch('size'); setF(f => ({ ...f, size: [Number(v) || 0, f.size[1]] })); }} /> ×
            <NumberInput w={110} step={16} min={64} value={form.size[1]} onChange={v => { touch('size'); setF(f => ({ ...f, size: [f.size[0], Number(v) || 0] })); }} /></Group></>}
          {tt.settings.map(x => <SettingField key={x.key} x={x} batch={batch} value={form.settings[x.key]} set={touched.current.has('set:' + x.key)}
            onChange={v => { touch('set:' + x.key); setF(f => ({ ...f, settings: { ...f.settings, [x.key]: v } })); }} />)}
          {tt.seedable ? <Radio.Group className={`${s.full} ${s.seeds}`} value={form.seeds.mode} aria-label="Seeds"
            onChange={v => { seedPicked.current = true; setF(f => ({ ...f, seeds: { ...f.seeds, mode: v as Seeds['mode'] } })); }}>
            <Stack gap={8}>
              <Radio value="same" label={batch ? 'Each image\'s own seed' : `This same seed (${tt.seed})`} />
              <Group gap={8}><Radio value="random" aria-label="Random seeds" />
                <NumberInput w={110} min={1} max={1000} value={form.seeds.count} onFocus={() => { seedPicked.current = true; setF(f => ({ ...f, seeds: { ...f.seeds, mode: 'random' } })); }}
                  onChange={v => setF(f => ({ ...f, seeds: { ...f.seeds, count: Number(v) || 1 } }))} /><Text size="sm">random seeds{batch ? ' each' : ''}</Text></Group>
              <Group gap={8}><Radio value="list" aria-label="Seed range" />
                <TextInput w={110} placeholder="1-100, 250" value={form.seeds.spec} autoComplete="off" onFocus={() => { seedPicked.current = true; setF(f => ({ ...f, seeds: { ...f.seeds, mode: 'list' } })); }}
                  onChange={e => { const v = e.currentTarget.value; setF(f => ({ ...f, seeds: { ...f.seeds, spec: v } })); }} /><Text size="sm">range{batch ? ', each' : ''}</Text></Group>
              <Text size="xs" c="dimmed">Done tasks are skipped</Text>
            </Stack>
          </Radio.Group> : <Text size="sm" c="dimmed" className={s.full}>No seed in this workflow: one task</Text>}
        </div>
      </div>
    </Modal.Body>
    <footer className={s.foot}>
      {blocked && t ? <div className={s.plan}><div>Can't queue this</div></div> : <PlanLine plan={plan} error={planError} checking={checking} />}
      <Button onClick={close}>Close</Button>
      <Tooltip label="Shift+click: queue at the top · Ctrl+Enter, Shift+Enter">
        <Button variant="filled" miw={150} disabled={blocked || sending || (!!plan && !plan.send) || (!plan && !checking)} onClick={e => send(e.shiftKey)}>
          {plan && !checking ? plan.send ? `Queue ${plan.send} job${plan.send === 1 ? '' : 's'}` : 'Nothing new' : 'Queue'}
        </Button>
      </Tooltip>
    </footer>
  </div>;
}

function ThumbOrPreview({ src }: { src: string | null }) {
  const preview = usePreviewUrl();
  return <Image src={src || preview} w={96} radius="md" className={s.thumb} alt="" />;
}

function SettingField({ x, value, batch, set, onChange }: { x: GenTemplate['settings'][0]; value: any; batch: boolean; set: boolean; onChange: (v: any) => void }) {
  const shown = batch && !set ? null : value;
  return <>
    <label className={s.lbl}>{x.label}</label>
    {x.type === 'select'
      ? <SearchSelect value={shown ?? null} placeholder={batch ? 'each image\'s own' : undefined} allowDeselect={false}
          data={[...new Set([...(x.options || []), ...(value != null && !batch ? [String(value)] : [])])]} onChange={v => v && onChange(v)} />
      : <NumberInput value={shown ?? ''} placeholder={batch ? 'each image\'s own' : undefined} step={x.type === 'int' ? 1 : 0.05} min={0} decimalScale={x.type === 'int' ? 0 : 3}
          onChange={v => onChange(v === '' ? '' : Number(v))} />}
  </>;
}

/** A workflow of yours from ComfyUI's workflows folder (it must be for the model's family). */
function OpenWorkflow({ onPick }: { onPick: (path: string) => void }) {
  const [want, setWant] = useState(false);
  const files = useWorkflowFiles(want);
  const btn = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!want || !files.data || !btn.current) return;
    setWant(false);
    showMenuAt(btn.current, files.data.length ? files.data.map(f => f.error ? { h: `${f.path}: ${f.error}` }
      : { label: `${f.path}${f.label ? ' · ' + f.label : ''}`, run: () => onPick(f.path) }) : [{ h: 'No workflows in ComfyUI' }]);
  }, [want, files.data]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <Tooltip label="Open workflow"><ActionIcon ref={btn} variant="default" size={36} aria-label="Open workflow"
    onClick={() => { files.refetch(); setWant(true); }}><Icon name="open" /></ActionIcon></Tooltip>;
}

export function NewTask() {
  const src = useSession(x => x.gen), set = useSession(x => x.set);
  const closer = useRef<() => void>(() => set({ gen: null }));  // closing asks first when changes would be lost
  return <Modal.Root opened={!!src} onClose={() => closer.current()} size={980} centered closeOnEscape={false}>
    <Modal.Overlay backgroundOpacity={0.55} blur={6} />
    <Modal.Content radius="lg">{src && <Window key={JSON.stringify(src)} src={src} closer={closer} />}</Modal.Content>
  </Modal.Root>;
}
