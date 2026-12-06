// The New task window: from an image (or several), a prompt's newest image, or a ComfyUI task. Model,
// workflow, prompt, size, settings, LoRAs and seeds; the plan (what is new) as you go; Queue sends it.
// Ctrl+Enter queues at the end, Shift+Enter (or Shift+click) at the top; the window stays open for the next.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Group, Stack, Text } from '@mantine/core';
import { useDebouncedValue } from '@mantine/hooks';
import { client, errorText, ok } from '../../api/client';
import { refresh, useGenTemplate, useLabels, usePref, useWorkflowFiles } from '../../api/queries';
import type { GenPlan, GenTemplate } from '../../api/types';
import { autoOpenPreview, useSession, type GenFill, type GenSource } from '../../store/session';
import { ui } from '../../store/ui';
import { goTool } from '../../app/nav';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import {
  ask, Clickable, ComfySelect, EngineNotice, Suggest, TagsField, Dialog, DialogBody, DialogHeader, DialogLayout, Dropdown, FormGrid, FormRow, GhostButton, IconButton, LoraToggles, Notice, NumberField, QueueFooter, ScopePicker, SectionTitle, type Seeds, SeedsPicker, showMenuAt, TextArea, TextBlock, Thumb, toast, toastError,
} from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';
import { usePreviewUrl } from '../preview/LivePreview';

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
  return { prompt: { positive: t.prompt.positive, g: t.prompt.g, l: t.prompt.l, negative: t.prompt.negative }, size: [t.size[0], t.size[1]],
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

/** The form with what came along (GenFill): only what this workflow has a place for, and only values it knows. */
function filled(t: GenTemplate, f: Form, fill: GenFill, touched: Set<string>): Form {
  const out = { ...f, settings: { ...f.settings } };
  if (t.prompt.editable) out.prompt = { positive: fill.positive, g: fill.positive, l: fill.positive, negative: fill.negative ?? f.prompt.negative };
  for (const x of t.settings) {
    const v = fill.settings?.[x.key];
    if (v == null || v === '' || (x.type === 'select' && !(x.options || []).includes(String(v)))) continue;
    out.settings[x.key] = v; touched.add('set:' + x.key);
  }
  if (fill.size && t.resizable) { out.size = fill.size; touched.add('size'); }
  if (fill.seed != null && t.seedable) out.seeds = { mode: 'list', count: 1, spec: String(fill.seed) };
  return out;
}

function PlanLine({ plan, error, checking }: { plan: GenPlan | null; error: string | null; checking: boolean }) {
  if (error) return <div className="bad" title={error}>{error}</div>;
  if (checking || !plan) return <div>{checking ? 'checking…' : ''}</div>;
  const parts = [`${plan.send} new job${plan.send === 1 ? '' : 's'}`];
  if (plan.exist) parts.push(`${plan.exist} already exist${plan.exist === 1 ? 's' : ''}`);
  if (plan.queued) parts.push(`${plan.queued} already queued`);
  if (plan.failed) parts.push(`${plan.failed} can't`);
  const more = plan.reasons?.length ? plan.reasons.join('; ') : plan.seeds.length ? `seeds ${plan.seeds.join(', ')}` : '';
  return <><div><b>{parts[0]}</b>{parts.slice(1).map(p => ` · ${p}`)}</div><small title={more}>{more}</small></>;
}

const OWN = "Each image's own";

function Window({ src, closer }: { src: GenSource; closer: React.MutableRefObject<() => void> }) {
  const set = useSession(x => x.set);
  const randomDefault = usePref<number>('new_task.seeds.random_count') ?? 10, rangeDefault = usePref<string>('new_task.seeds.range') ?? '1-100';
  const total = useGalleryPage(p => p.total), inGallery = ui().tab === 'gallery';
  const sel = src.images || [];
  const options = src.image != null && !src.task ? scopes(sel.length, total, inGallery) : [];
  const [scope, setScope] = useState<Scope>(sel.length > 1 ? 'sel' : 'one');
  // the collection and tags its images get. From an image, a prompt or a job: its prompt's, unless given here (a
  // filter that happens to be on must not send a prompt's images elsewhere). From nothing: the gallery's, when it
  // shows one collection or some tags
  const blank = src.image == null && !src.prompt && !src.task && !src.tasks?.length;
  const [coll, setColl] = useState(() => (blank ? ui().f.coll?.[0] : '') ?? ''), [tags, setTags] = useState<string[]>(() => (blank ? ui().f.tag : []) ?? []);
  const { data: known } = useLabels();
  const jobs = (src.tasks?.length || 0) > 1 ? src.tasks! : null;  // jobs selected in the Queue tab
  const batch = scope !== 'one' || !!jobs;

  const [pick, setPick] = useState({ model: '', workflow: '', shelfFirst: false, by: null as null | 'model' | 'workflow' });
  const params = useMemo(() => ({ image: src.image, prompt: src.prompt, task: src.task, blank, model: pick.model, workflow: pick.workflow, shelf_first: pick.shelfFirst }), [src, pick, blank]);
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
      base.current = f; baseT.current = t;
      if (blank) seedPicked.current = true;  // no seed to keep: random ones, or the one that came along
      setForm(src.fill ? filled(t, f, src.fill, touched.current) : f);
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
      image_id: t.image_id, task_id: t.task_id, blank, model: t.model, workflow: t.workflow,
      prompt: p.editable ? (p.kind === 'gl' ? { g: form.prompt.g, l: form.prompt.l, negative: form.prompt.negative } as Record<string, string> : { positive: form.prompt.positive, negative: form.prompt.negative }) : null,
      size: t.resizable ? form.size : null, settings: form.settings, loras: form.loras,
      seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count,
    };
  }, [t, form, batch, batchModel, blank]);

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
  const labels = coll.trim() || tags.length ? { collection: coll.trim() || null, tags } : {};
  const [debounced] = useDebouncedValue(body, 300);
  const [plan, setPlan] = useState<GenPlan | null>(null), [planError, setPlanError] = useState<string | null>(null), [nonce, setNonce] = useState(0);
  const blocked = !t || !!t.problem || t.missing.length > 0 || !t.comfy.ok;
  useEffect(() => {
    if (!debounced || blocked) { setPlan(null); return; }
    const ctl = new AbortController();
    setPlanError(null);
    ok(client.POST('/api/gen/plan', { body: debounced, signal: ctl.signal })).then(setPlan).catch(e => { if (e.name !== 'AbortError') { setPlan(null); setPlanError(errorText(e)); } });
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
      const r = await ok(client.POST('/api/gen/submit', { body: { ...body, ...labels, front } }));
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
  const close = async () => {
    if (changed && sent.current !== JSON.stringify(body)
      && !await ask({ title: 'Discard your changes?', message: 'Your changes to the prompt, model and settings will be lost.', action: 'Discard', danger: true, cancel: 'Keep editing' })) return;
    set({ gen: null });
  };
  closer.current = close;

  const touch = (k: string) => touched.current.add(k);
  const setF = (f: (x: Form) => Form) => setForm(x => x && f(x));
  const reload = (p: Partial<typeof pick>) => setPick(x => ({ ...x, ...p }));

  if (!shown || !form) return <>
    <DialogHeader title="New task" onClose={() => set({ gen: null })} />
    <DialogBody>{tq.error ? <Notice>{errorText(tq.error)}</Notice> : <Text c="dimmed">Loading…</Text>}</DialogBody>
  </>;

  const tt = shown, p = tt.prompt;
  const n = batch ? ids?.length ?? 0 : 1;
  const sub = jobs ? `${jobs.length} jobs` : tt.task_id ? 'from a ComfyUI job' : blank ? 'a new image' : batch ? `${n} images` : `from image #${tt.image_id}${src.prompt ? ', the newest of this prompt' : ''}`;
  const prompt = (k: 'positive' | 'g' | 'l' | 'negative', label: string, rows: [number, number], gl = false) => <>
    <SectionTitle as="h4">{label}</SectionTitle>
    <TextArea minRows={rows[0]} maxRows={rows[1]} value={form.prompt[k]} onChange={v => {
      if (gl) touch('prompt:gl');
      setF(f => ({ ...f, prompt: k === 'positive' ? { ...f.prompt, positive: v, g: v, l: v } : { ...f.prompt, [k]: v } }));
    }} />
  </>;
  const aside = <Stack gap={6}>
    <Group align="flex-start" gap="sm" wrap="nowrap" display={blank ? 'none' : undefined}>
      <ThumbOrPreview src={tt.thumb} />
      <Stack gap={8}>
        {!batch && <Text size="sm">seed {tt.seed ?? '—'}</Text>}
        <ScopePicker value={scope} onChange={setScope} options={options} />
      </Stack>
    </Group>
    {batch ? <Text size="sm" c="dimmed" mt="sm">Each {jobs ? 'job' : 'image'} keeps its own prompt and size.</Text> : !p.editable
      ? <><SectionTitle as="h4" aside="built from several nodes">Prompt</SectionTitle><TextBlock>{p.positive}</TextBlock></>
      : <>
        {p.kind === 'gl' ? <>{prompt('g', 'Prompt G', [3, 8], true)}{prompt('l', 'Prompt L', [2, 6], true)}</> : prompt('positive', 'Prompt', [4, 10])}
        {p.negative_used ? prompt('negative', 'Negative', [2, 6]) : <SectionTitle as="h4" aside={`not used by ${tt.family_label}`}>Negative</SectionTitle>}
      </>}
    {tt.loras.length > 0 && <><SectionTitle as="h4">LoRAs</SectionTitle>
      <LoraToggles loras={tt.loras.map(l => ({ key: l.key, label: l.label, file: !!l.file }))} batch={batch}
        value={k => batch && !touched.current.has('lora:' + k) ? null : !!form.loras[k]}
        onSet={(k, on) => {
          if (on == null) touched.current.delete('lora:' + k); else touch('lora:' + k);
          setF(f => ({ ...f, loras: { ...f.loras, [k]: !!on } }));
        }} /></>}
  </Stack>;
  const own = batch && !batchModel;
  return <>
    <DialogHeader title="New task" subtitle={sub} onClose={close} />
    <DialogBody>
      <DialogLayout aside={aside} asideWidth="1fr" mainWidth="1.1fr">
        <FormGrid>
          {!tt.comfy.ok && <FormRow full><EngineNotice conn={tt.comfy} /></FormRow>}
          {tt.problem && <FormRow full><Notice>{tt.problem}</Notice></FormRow>}
          {tt.warning && <FormRow full><Notice tone="warn">{tt.warning}</Notice></FormRow>}
          {tt.missing.length > 0 && <FormRow full><Notice>Missing: {tt.missing.map(m => m.file).join(', ')} · <Clickable link
            onClick={() => { set({ gen: null }); goTool('workflows'); }}>Workflows</Clickable></Notice></FormRow>}
          <FormRow label="Collection">
            <Suggest size="xs" placeholder={blank ? 'none' : "its prompt's"} value={coll} onChange={setColl} aria-label="Collection"
              data={known?.collections.map(c => c.name).filter(c => c !== 'default') ?? []} />
          </FormRow>
          <FormRow label="Tags">
            <TagsField size="xs" placeholder={tags.length ? '' : blank ? 'none' : "its prompt's"} value={tags} onChange={setTags} data={known?.tags.map(t => t.name) ?? []} aria-label="Tags" />
          </FormRow>
          <FormRow label="Model">
            <ComfySelect value={own ? '' : tt.model} auto={batch ? OWN : undefined}
              data={tt.models.map(g => ({ group: g.label, items: g.files.map(f => ({ value: f.file, label: f.label })) }))}
              onChange={v => {
                if (!v) { setBatchModel(false); reload({ model: '', workflow: '', by: 'model' }); return; }
                setBatchModel(true);
                // another model may mean another family and workflow; away from the image's own workflow, stay away
                reload({ model: v, workflow: tt.workflow.startsWith('file:') ? tt.workflow : '', shelfFirst: tt.workflow !== 'own', by: 'model' });
              }} />
          </FormRow>
          <FormRow label="Workflow">
            <Group gap={4} wrap="nowrap">
              <Dropdown style={{ flex: 1 }} disabled={own || tt.workflows.length < 2} value={own ? 'own' : tt.workflow}
                data={tt.workflows.map(w => ({ value: w.name, label: own && w.name === 'own' ? OWN : blank && w.name === 'own' ? 'Plain' : wfLabel(w), disabled: !!w.error && w.name !== tt.workflow }))}
                onChange={v => reload({ model: pick.model || tt.model, workflow: v, shelfFirst: false, by: 'workflow' })} />
              {!batch && <OpenWorkflow onPick={path => reload({ model: pick.model || tt.model, workflow: 'file:' + path, by: 'workflow' })} />}
              {tt.workflow.startsWith('file:') && !tt.problem && <GhostButton title="Copy this workflow into ComfyShelf"
                onClick={async () => { try { const r = await ok(client.PUT('/api/workflows/shelve', { body: { path: tt.workflow.slice(5), family: tt.family } })); toast(`Added to ${tt.family_label}`); refresh.workflows(); reload({ workflow: r.name }); } catch (e) { toastError(e); } }}>
                Add to shelf</GhostButton>}
            </Group>
          </FormRow>
          {!batch && tt.resizable && <FormRow label="Size"><Group gap={6} wrap="nowrap">
            <NumberField kind="size" w={110} value={form.size[0]} onChange={v => { touch('size'); setF(f => ({ ...f, size: [Number(v) || 0, f.size[1]] })); }} /> ×
            <NumberField kind="size" w={110} value={form.size[1]} onChange={v => { touch('size'); setF(f => ({ ...f, size: [f.size[0], Number(v) || 0] })); }} /></Group></FormRow>}
          {tt.settings.map(x => <SettingField key={x.key} x={x} batch={batch} value={form.settings[x.key]} set={touched.current.has('set:' + x.key)}
            onChange={v => { touch('set:' + x.key); setF(f => ({ ...f, settings: { ...f.settings, [x.key]: v } })); }} />)}
          <FormRow full>{tt.seedable
            ? <SeedsPicker value={form.seeds} each={batch} same={batch ? 'Each image\'s own seed' : blank ? '' : `This same seed (${tt.seed})`}
                onPick={() => { seedPicked.current = true; }} onChange={v => setF(f => ({ ...f, seeds: v }))} />
            : <Text size="sm" c="dimmed">No seed in this workflow: one task</Text>}</FormRow>
        </FormGrid>
      </DialogLayout>
    </DialogBody>
    <QueueFooter onClose={close} onQueue={send} onEscape={() => { if (!useSession.getState().alias) close(); }} minWidth={150}
      status={blocked && t ? <div>Can't queue this</div> : <PlanLine plan={plan} error={planError} checking={checking} />}
      disabled={blocked || sending || (!!plan && !plan.send) || (!plan && !checking)}
      label={plan && !checking ? plan.send ? `Queue ${plan.send} job${plan.send === 1 ? '' : 's'}` : 'Nothing new' : 'Queue'} />
  </>;
}

function ThumbOrPreview({ src }: { src: string | null }) {
  const preview = usePreviewUrl();
  return <Thumb src={src || preview} />;
}

function SettingField({ x, value, batch, set, onChange }: { x: GenTemplate['settings'][0]; value: any; batch: boolean; set: boolean; onChange: (v: any) => void }) {
  const shown = batch && !set ? null : value;
  return <FormRow label={x.label}>
    {x.type === 'select'
      ? <Dropdown searchable value={shown ?? null} placeholder={batch ? 'each image\'s own' : undefined} data={x.options || []} onChange={onChange} />
      : <NumberField kind={x.type === 'int' ? 'int' : 'float'} value={shown ?? ''} placeholder={batch ? 'each image\'s own' : undefined} min={0}
          onChange={v => onChange(v === '' ? '' : Number(v))} />}
  </FormRow>;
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
  return <IconButton ref={btn} icon="open" tone="default" size={36} label="Open workflow" onClick={() => { files.refetch(); setWant(true); }} />;
}

export function NewTask() {
  const src = useSession(x => x.gen), set = useSession(x => x.set);
  const closer = useRef<() => void>(() => set({ gen: null }));  // closing asks first when changes would be lost
  return <Dialog opened={!!src} onClose={() => closer.current()} size={980} closeOnEscape={false}>
    {src && <Window key={JSON.stringify(src)} src={src} closer={closer} />}
  </Dialog>;
}
