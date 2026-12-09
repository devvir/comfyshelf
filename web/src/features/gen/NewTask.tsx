// The New task window: from an image (or several), a prompt's newest image, or a ComfyUI task. Model,
// workflow, prompt, size, settings, LoRAs and seeds; the plan (what is new) as you go; Queue sends it.
// Ctrl+Enter queues at the end, Shift+Enter (or Shift+click) at the top; the window stays open for the next.
// Several images (a batch) work as if each were opened alone and given the same changes: a field shows what they
// have in common, or "Varies"; only what you change goes to all, the rest stays each one's own. A prompt field that
// varies takes text before or after each one's own (Prepend, Append). Jobs several images would make count once.
import { useEffect, useMemo, useRef, useState } from 'react';
import { Group, Stack, Text } from '../../ui';
import { useDebouncedValue } from '../../ui';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { refresh, useGenTemplate, usePref, useWorkflowFiles } from '../../api/queries';
import type { GenPlan, GenTemplate } from '../../api/types';
import { autoOpenPreview, useSession, type GenFill, type GenSource } from '../../store/session';
import { known } from '../attributes/api';
import { CreateRows, fromFilters, VARIES, VARIES_TIP, type Values } from '../attributes/Create';
import { ui } from '../../store/ui';
import { goTool } from '../../app/nav';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import {
  ask, askText, Button, Clickable, ComfySelect, EngineNotice, Dialog, DialogBody, DialogHeader, DialogLayout, Dropdown, FormGrid, FormRow, GhostButton, IconButton, LoraList, Segmented, Notice, NumberField, QueueFooter, ScopePicker, SectionTitle, type Seeds, SeedsPicker, showMenuAt, TextArea, TextBlock, Thumb, toast, toastError,
} from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';
import { shortName } from '../../lib/format';
import { usePreviewUrl } from '../preview/LivePreview';

interface Form {
  prompt: { positive: string; g: string; l: string; negative: string };
  size: [number, number];
  settings: Record<string, any>;  // batch: only the ones set for all
  loras: Lora[];                  // the workflow's LoRAs as they will be (a batch: those added to each image's own, or in their place)
  lorasMode: 'own' | 'add' | 'set';  // a batch: each image's own LoRAs, these added to them, or these for all
  seeds: Seeds;
}
type Lora = { name: string; strength: number; clip: number | null };
const sameLoras = (a: Lora[], b: Lora[]) => a.length === b.length && a.every((l, i) => l.name === b[i].name && l.strength === b[i].strength && (l.clip ?? null) === (b[i].clip ?? null));
/** The list as the server takes it: rows still without a LoRA left out; no clip strength where the workflow has no place for one. */
const lorasOut = (ls: Lora[], clip: boolean) => ls.filter(l => l.name).map(l => ({ name: l.name, strength: l.strength, clip: clip ? l.clip : null }));
const wfLabel = (w: { name: string; error: string | null }) => w.name === 'own' ? "This image's" : w.name.startsWith('file:') ? w.name.slice(5).replace(/^.*\//, '') + ' (file)'
  : w.name + (w.error ? ` (${w.error})` : '');

function formFrom(t: GenTemplate, seeds: Seeds): Form {
  return { prompt: { positive: t.prompt.positive, g: t.prompt.g, l: t.prompt.l, negative: t.prompt.negative }, size: [t.size[0], t.size[1]],
    settings: Object.fromEntries(t.settings.map(x => [x.key, x.value])), loras: t.loras.map(l => ({ ...l })), lorasMode: 'own', seeds };
}

/** What you changed by hand stays, whatever the model or workflow (the LoRAs too); within a family, another model
 * also keeps the settings as they are. The rest comes from the new model and workflow (their own size, steps...). */
function carry(t: GenTemplate, was: Form, wasFamily: string, byModel: boolean, touched: Set<string>): Form {
  const kin = wasFamily === t.family, mine = (k: string) => touched.has(k), f = formFrom(t, was.seeds);
  if (mine('loras')) { f.loras = was.loras; f.lorasMode = was.lorasMode; }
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
  if (plan.failed) parts.push(`${plan.failed} cannot be generated`);
  const more = plan.reasons?.length ? plan.reasons.join('; ') : plan.seeds.length ? `seeds ${plan.seeds.join(', ')}` : '';
  return <><div><b>{parts[0]}</b>{parts.slice(1).map(p => ` · ${p}`)}</div><small title={more}>{more}</small></>;
}

const OWN = "Each image's own";
type Field = 'positive' | 'g' | 'l' | 'negative';
type Adds = Partial<Record<Field, { before?: string; after?: string }>>;

function Window({ src, closer }: { src: GenSource; closer: React.MutableRefObject<() => void> }) {
  const set = useSession(x => x.set);
  const randomDefault = usePref<number>('new_task.seeds.random_count') ?? 10, rangeDefault = usePref<string>('new_task.seeds.range') ?? '1-100';
  const total = useGalleryPage(p => p.total), inGallery = ui().tab === 'gallery';
  const sel = src.images || [];
  const withJobs = sel.length && src.tasks?.length ? src.tasks : [];  // images being made, picked with the images: their jobs
  const options = src.image != null && !src.task ? scopes(sel.length + withJobs.length, total, inGallery) : [];
  const [scope, setScope] = useState<Scope>(sel.length > 1 || withJobs.length ? 'sel' : 'one');
  // what its images get (the attributes given at creation: collection, tags...): each takes its source's (an image's,
  // a job's); only what is changed here goes to all. From nothing: the gallery's, when its filters pick some
  const blank = src.image == null && !src.prompt && !src.task && !src.tasks?.length;
  const [given, setGiven] = useState<Values>(() => (blank ? fromFilters(known(), ui().f) : {}));
  const jobs = !sel.length && (src.tasks?.length || 0) > 1 ? src.tasks! : null;  // jobs selected in the Queue tab
  const batch = scope !== 'one' || !!jobs;

  const [pick, setPick] = useState({ model: '', workflow: '', shelfFirst: false, by: null as null | 'model' | 'workflow' });
  const params = useMemo(() => ({ image: src.image, prompt: src.prompt, task: src.task, blank, model: pick.model, workflow: pick.workflow, shelf_first: pick.shelfFirst }), [src, pick, blank]);
  const tq = useGenTemplate(params);
  const t = tq.data && !tq.isPlaceholderData ? tq.data : null;  // the template for the current pick
  const shown = tq.data;                                         // what the window shows (the previous one while the next loads)

  const [form, setForm] = useState<Form | null>(null);
  const [formOf, setFormOf] = useState<GenTemplate | null>(null);  // the template the form was last made to fit
  const base = useRef<Form | null>(null), baseT = useRef<GenTemplate | null>(null), family = useRef('');
  const touched = useRef(new Set<string>()), seedPicked = useRef(false);
  const [batchModel, setBatchModel] = useState(false);  // batch: one model for all (else each image's own)
  const [adds, setAdds] = useState<Adds>({});           // batch: text before and after each image's own prompt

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
    setFormOf(t);
  }, [t]);  // eslint-disable-line react-hooks/exhaustive-deps

  // the request as it stands
  const req = useMemo(() => {
    if (!t || !form) return null;
    const seeds = t.seedable ? form.seeds : { mode: 'same' as const, count: 1, spec: '' };
    const p = t.prompt;
    if (batch) {
      const set = (['positive', 'g', 'l', 'negative'] as Field[]).filter(k => touched.current.has('prompt:' + k));
      return {
        model: batchModel ? t.model : null, workflow: batchModel ? t.workflow : null,
        prompt: set.length ? Object.fromEntries(set.map(k => [k, form.prompt[k]])) : null,
        prompt_add: Object.keys(adds).length ? adds as Record<string, Record<string, string>> : null,
        size: touched.current.has('size') && form.size.every(x => x > 0) ? form.size : null,
        settings: Object.fromEntries(Object.entries(form.settings).filter(([k, v]) => touched.current.has('set:' + k) && v !== '' && v != null)),
        loras: form.lorasMode === 'own' ? null : lorasOut(form.loras, t.lora_clip), loras_mode: form.lorasMode === 'add' ? 'add' as const : 'set' as const,
        seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count,
      };
    }
    return {
      image_id: t.image_id, task_id: t.task_id, blank, model: t.model, workflow: t.workflow,
      prompt: p.editable ? (p.kind === 'gl' ? { g: form.prompt.g, l: form.prompt.l, negative: form.prompt.negative } as Record<string, string> : { positive: form.prompt.positive, negative: form.prompt.negative }) : null,
      size: t.resizable ? form.size : null, settings: form.settings, loras: lorasOut(form.loras, t.lora_clip),
      seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count,
    };
  }, [t, form, batch, batchModel, blank, adds]);

  // anything changed from the image: "this same seed" is for comparing. Unchanged, it would be the image itself: other seeds then.
  const changed = useMemo(() => {
    if (!t || !form || !base.current || !baseT.current) return false;
    if (batch) return batchModel || Object.keys((req as any)?.settings || {}).length > 0 || (req as any)?.loras != null
      || !!(req as any)?.prompt || !!(req as any)?.prompt_add || !!(req as any)?.size;
    const b = base.current, bt = baseT.current, p = bt.prompt;
    const promptChanged = t.prompt.editable && (t.prompt.kind === 'gl' ? form.prompt.g !== p.g || form.prompt.l !== p.l : form.prompt.positive !== p.positive)
      || (t.prompt.editable && p.negative_used && form.prompt.negative !== p.negative);
    return t.workflow !== 'own' || t.model !== bt.model || !!promptChanged || (t.resizable && (form.size[0] !== b.size[0] || form.size[1] !== b.size[1]))
      || bt.settings.some(x => form.settings[x.key] !== x.value) || !sameLoras(form.loras.filter(l => l.name), bt.loras);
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
  const more = scope === 'sel' && withJobs.length ? { task_ids: withJobs } : {};  // the selection's images being made too
  const body = useMemo(() => req && (jobs ? { ...req, task_ids: jobs } : batch ? ids && { ...req, image_ids: ids, ...more } : req), [req, batch, ids, jobs, scope]);  // eslint-disable-line react-hooks/exhaustive-deps
  // a batch: what its images have in common, with the model and workflow for all when one is chosen
  const commonBody = useMemo(() => !batch || !t ? null : jobs ? { task_ids: jobs, model: batchModel ? t.model : null, workflow: batchModel ? t.workflow : null }
    : ids && { image_ids: ids, ...more, model: batchModel ? t.model : null, workflow: batchModel ? t.workflow : null }, [batch, jobs, ids, batchModel, t, scope]);  // eslint-disable-line react-hooks/exhaustive-deps
  const common = useQuery({ queryKey: ['gen-common', commonBody], enabled: !!commonBody, staleTime: 30_000,
    queryFn: ({ signal }) => ok(client.POST('/api/gen/common', { body: commonBody!, signal })) }).data;
  const labels = Object.keys(given).length ? { attributes: given } : {};
  // what the new images take from their source (a batch: what all have; null where they differ)
  const fromSource = (batch ? common?.attributes : shown?.attributes) as Record<string, unknown> | undefined;
  const [sourceValues, varies] = useMemo(() => {
    const all = Object.entries(fromSource ?? {});
    return [Object.fromEntries(all.filter(([, v]) => v != null)), all.filter(([, v]) => v == null).map(([k]) => k)] as const;
  }, [fromSource]);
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
      toast(`${r.sent} job${r.sent === 1 ? '' : 's'} queued${front ? ' at the top' : ''}.${skipped ? ` ${skipped} skipped as duplicates.` : ''}${r.failed ? ` ${r.failed} could not be queued.` : ''}`);
      if (r.error) toast(`Queueing stopped: ${r.error}`);
      autoOpenPreview(); refresh.queue();
      setPlan(null); setNonce(n => n + 1);  // what's new now
    } catch (e) { setPlanError(errorText(e)); }
    finally { setSending(false); }
  };
  // ...once the form fits it: sent a render earlier, it would be the form of the model before
  useEffect(() => { if (!tq.isFetching && t && formOf === t && pending.current != null) { const f = pending.current; pending.current = null; send(f); } }, [tq.isFetching, t, formOf]);  // eslint-disable-line react-hooks/exhaustive-deps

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
  const n = batch ? (ids?.length ?? 0) + (scope === 'sel' ? withJobs.length : 0) : 1;
  const sub = jobs ? `${jobs.length} jobs` : tt.task_id ? 'from a ComfyUI job' : blank ? 'a new image' : batch ? `${n} images` : `From image #${tt.image_id}`;
  const prompt = (k: 'positive' | 'g' | 'l' | 'negative', label: string, rows: [number, number], gl = false) => <>
    <SectionTitle as="h4">{label}</SectionTitle>
    <TextArea minRows={rows[0]} maxRows={rows[1]} value={form.prompt[k]} onChange={v => {
      if (gl) touch('prompt:gl');
      setF(f => ({ ...f, prompt: k === 'positive' ? { ...f.prompt, positive: v, g: v, l: v } : { ...f.prompt, [k]: v } }));
    }} />
  </>;
  // a batch's prompt field: what all have, editable for all; or "Varies", with text to add before or after each one's own
  const batchPrompt = (k: Field, label: string, rows: [number, number]) => {
    const mine = touched.current.has('prompt:' + k), cv = common?.prompt[k];
    const add = adds[k] ?? {};
    const addText = async (where: 'before' | 'after') => {
      const text = await askText({ title: `${where === 'before' ? 'Prepend to' : 'Append to'} ${label.toLowerCase()}`, action: where === 'before' ? 'Prepend' : 'Append',
        message: `The text is added ${where === 'before' ? 'before' : 'after'} each image's own ${label.toLowerCase()}.`,
        input: { label: 'Text', value: add[where] ?? '', multiline: true } });
      if (text == null) return;
      setAdds(a => ({ ...a, [k]: { ...a[k], [where]: text } }));
    };
    const drop = (where: 'before' | 'after') => setAdds(a => {
      const rest = { ...a[k] }; delete rest[where];
      const out = { ...a }; if (Object.keys(rest).length) out[k] = rest; else delete out[k];
      return out;
    });
    return <>
      <SectionTitle as="h4">{label}</SectionTitle>
      {mine || cv != null
        ? <TextArea minRows={rows[0]} maxRows={rows[1]} value={mine ? form.prompt[k] : cv!} aria-label={label}
            onChange={v => { touch('prompt:' + k); setF(f => ({ ...f, prompt: { ...f.prompt, [k]: v } })); }} />
        : <>
          <div title={VARIES_TIP}><TextArea minRows={1} maxRows={1} value="" placeholder={VARIES} disabled aria-label={label} onChange={() => {}} /></div>
          <Group gap={6} mt={4}>
            <Button size="compact-xs" onClick={() => addText('before')}>Prepend...</Button>
            <Button size="compact-xs" onClick={() => addText('after')}>Append...</Button>
          </Group>
          {(['before', 'after'] as const).filter(w => add[w]).map(w => <Group key={w} gap={6} mt={4} wrap="nowrap">
            <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>{w === 'before' ? 'Before:' : 'After:'}</Text>
            <Text size="xs" truncate="end" title={add[w]}>{add[w]}</Text>
            <IconButton icon="close" size="sm" label={`Remove the text ${w} the ${label.toLowerCase()}`} tip="Remove" onClick={() => drop(w)} />
          </Group>)}
        </>}
    </>;
  };
  const aside = <Stack gap={6}>
    <Group align="flex-start" gap="sm" wrap="nowrap" display={blank ? 'none' : undefined}>
      <ThumbOrPreview src={tt.thumb} />
      <Stack gap={8}>
        {!batch && <Text size="sm">seed {tt.seed ?? '—'}</Text>}
        <ScopePicker value={scope} onChange={setScope} options={options} />
      </Stack>
    </Group>
    {batch ? (p.editable ? <>
        {p.kind === 'gl' ? <>{batchPrompt('g', 'Prompt G', [3, 8])}{batchPrompt('l', 'Prompt L', [2, 6])}</> : batchPrompt('positive', 'Prompt', [4, 10])}
        {p.negative_used ? batchPrompt('negative', 'Negative', [2, 6]) : <SectionTitle as="h4" aside={`Not used by ${tt.family_label}`}>Negative</SectionTitle>}
      </> : <Text size="sm" c="dimmed" mt="sm">Each {jobs ? 'job' : 'image'} keeps its own prompt. The prompt of this workflow cannot be changed.</Text>) : !p.editable
      ? <><SectionTitle as="h4" aside="Read-only in this workflow">Prompt</SectionTitle><TextBlock>{p.positive}</TextBlock></>
      : <>
        {p.kind === 'gl' ? <>{prompt('g', 'Prompt G', [3, 8], true)}{prompt('l', 'Prompt L', [2, 6], true)}</> : prompt('positive', 'Prompt', [4, 10])}
        {p.negative_used ? prompt('negative', 'Negative', [2, 6]) : <SectionTitle as="h4" aside={`Not used by ${tt.family_label}`}>Negative</SectionTitle>}
      </>}
    <SectionTitle as="h4" aside={!tt.lora_clip && form.loras.length > 0 ? 'Model strength only in this workflow' : undefined}>LoRAs</SectionTitle>
    {batch && <Segmented size="xs" aria-label="LoRAs for these images" value={form.lorasMode}
      data={[{ value: 'own', label: `Each ${jobs ? "job's" : "image's"} own` }, { value: 'add', label: 'Add to each' }, { value: 'set', label: 'Same for all' }]}
      onChange={m => {
        touch('loras');
        setF(f => ({ ...f, lorasMode: m as Form['lorasMode'], loras: m === 'set' ? (common?.loras ?? []).map(l => ({ ...l })) : [] }));
      }} />}
    {batch && form.lorasMode === 'own'
      ? <Text size="sm" c="dimmed">{common?.loras ? (common.loras.length ? common.loras.map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') : 'None') : 'Varies'}</Text>
      : <LoraList value={form.loras} names={tt.lora_names} clip={tt.lora_clip}
          quick={tt.lora_suggested.map(q => ({ label: q.label, name: q.file ?? null, strength: q.strength }))}
          onChange={v => { touch('loras'); setF(f => ({ ...f, loras: v.map(l => ({ name: l.name, strength: l.strength, clip: l.clip ?? null })) })); }}
          onCommit={v => { touch('loras'); setF(f => ({ ...f, loras: v.map(l => ({ name: l.name, strength: l.strength, clip: l.clip ?? null })) })); }} />}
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
          <CreateRows shown={sourceValues} varies={varies} changed={given} onChange={setGiven} />
          <FormRow label="Model">
            <ComfySelect value={own ? common?.model ?? '' : tt.model} auto={batch ? OWN : undefined}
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
              {tt.workflow.startsWith('file:') && !tt.problem && <GhostButton
                onClick={async () => { try { const r = await ok(client.PUT('/api/workflows/shelve', { body: { path: tt.workflow.slice(5), family: tt.family } })); toast(`Workflow saved to ${tt.family_label}.`); refresh.workflows(); reload({ workflow: r.name }); } catch (e) { toastError(e); } }}>
                Save to {tt.family_label} workflows</GhostButton>}
            </Group>
          </FormRow>
          {tt.resizable && (() => {
            // a batch: what all have, or Varies; a change sets it for all (its other side from what all have, if they do)
            const mine = !batch || touched.current.has('size'), shownSize = mine ? form.size : common?.size ?? null;
            const put = (i: 0 | 1, v: unknown) => {
              const start = mine ? form.size : (common?.size as [number, number] | null) ?? [0, 0];
              touch('size'); setF(f => { const s: [number, number] = [start[0], start[1]]; s[i] = Number(v) || 0; return { ...f, size: s }; });
            };
            return <FormRow label="Size"><Group gap={6} wrap="nowrap" title={shownSize ? undefined : VARIES_TIP}>
              <NumberField kind="size" w={110} value={shownSize?.[0] ?? ''} placeholder={shownSize ? undefined : VARIES} aria-label="Width" onChange={v => put(0, v)} /> ×
              <NumberField kind="size" w={110} value={shownSize?.[1] ?? ''} placeholder={shownSize ? undefined : VARIES} aria-label="Height" onChange={v => put(1, v)} /></Group></FormRow>;
          })()}
          {tt.settings.map(x => <SettingField key={x.key} x={x} batch={batch} value={form.settings[x.key]} set={touched.current.has('set:' + x.key)} all={common?.settings[x.key]}
            onChange={v => { touch('set:' + x.key); setF(f => ({ ...f, settings: { ...f.settings, [x.key]: v } })); }} />)}
          <FormRow full>{tt.seedable
            ? <SeedsPicker value={form.seeds} each={batch} same={batch ? `This same seed (${common?.seed ?? 'various'})` : blank ? '' : `This same seed (${tt.seed})`}
                onPick={() => { seedPicked.current = true; }} onChange={v => setF(f => ({ ...f, seeds: v }))} />
            : <Text size="sm" c="dimmed">This workflow has no seed. One job will be queued.</Text>}</FormRow>
        </FormGrid>
      </DialogLayout>
    </DialogBody>
    <QueueFooter onClose={close} onQueue={send} onEscape={() => { if (!useSession.getState().alias) close(); }} minWidth={150}
      status={blocked && t ? <div>ComfyUI is missing files this job needs.</div> : <PlanLine plan={plan} error={planError} checking={checking} />}
      disabled={blocked || sending || (!!plan && !plan.send) || (!plan && !checking)}
      label={plan && !checking ? plan.send ? `Queue ${plan.send} job${plan.send === 1 ? '' : 's'}` : 'Nothing new' : 'Queue'} />
  </>;
}

function ThumbOrPreview({ src }: { src: string | null }) {
  const preview = usePreviewUrl();
  return <Thumb src={src || preview} />;
}

/** A setting. A batch: what all have (all), or Varies; a change sets it for all. */
function SettingField({ x, value, batch, set, all, onChange }: { x: GenTemplate['settings'][0]; value: any; batch: boolean; set: boolean; all?: any; onChange: (v: any) => void }) {
  const shown = batch && !set ? all ?? null : value, varies = batch && !set && all == null;
  return <FormRow label={x.label}><div title={varies ? VARIES_TIP : undefined}>
    {x.type === 'select'
      ? <Dropdown searchable value={shown ?? null} placeholder={varies ? VARIES : undefined} data={x.options || []} onChange={onChange} aria-label={x.label} />
      : <NumberField kind={x.type === 'int' ? 'int' : 'float'} value={shown ?? ''} placeholder={varies ? VARIES : undefined} min={0} aria-label={x.label}
          onChange={v => onChange(v === '' ? '' : Number(v))} />}
  </div></FormRow>;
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
      : { label: `${f.path}${f.label ? ' · ' + f.label : ''}`, run: () => onPick(f.path) }) : [{ h: 'No saved workflows.' }]);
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
