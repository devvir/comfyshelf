// The New task window: from an image (or several), a prompt's newest image, or a ComfyUI task. Model,
// workflow, prompt, size, settings, LoRAs and seeds; the plan (what is new) as you go; Queue sends it.
// Ctrl+Enter queues at the end, Shift+Enter (or Shift+click) at the top; the window stays open for the next.
// Several images (a batch) work as if each were opened alone and given the same changes: a field shows what they
// have in common, or "Varies"; only what you change goes to all, the rest stays each one's own. A prompt field that
// varies takes text before or after each one's own (Prepend, Append). Jobs several images would make count once.
import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import { RewriteWindow } from '../prompting/RewriteWindow';
import { Group, Stack, Text } from '../../ui';
import { useQuery } from '@tanstack/react-query';
import { client, errorText, ok } from '../../api/client';
import { refresh, useGenTemplate } from '../../api/queries';
import { useStoredOnly } from '../archive/stored';
import type { GenTemplate } from '../../api/types';
import { useSession, type GenSource } from '../../store/session';
import { known } from '../attributes/api';
import { asked } from '../queue/asking';
import { CreateRows, fromFilters, VARIES, VARIES_TIP, type Values } from '../attributes/Create';
import { ui } from '../../store/ui';
import { whyBlocked } from '../task/blocked';
import { neededModel, TaskNotices } from '../task/TaskNotices';
import { useSeedDefaults } from '../task/seeds';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import {
  ask, askText, Button, ChipGroup, ComfySelect, Dialog, DialogBody, DialogHeader, DialogLayout, Dropdown, FormGrid, FormRow, GhostButton, Hint, IconButton, LoraList, MoreSettings, Segmented, Notice, NumberField, QueueFooter, ScopePicker, SectionTitle, SeedsPicker, SettingField, TextBlock, TextOf, toast, toastError,
} from '../../ui';
import { galleryItems, useGalleryPage } from '../gallery/useGallery';
import { isVideo, plural, shortName } from '../../lib/format';
import { again as changesAgain, carry, filled, formFrom, keep, slim, type Draft, type Kept, lorasOut, promptChanged, sameLoras, type Form } from './form';
import { lengthened, workflowFor } from './length';
import { LengthRow } from './LengthRow';
import { SoundRow, type Sound } from './SoundRow';
import { OpenWorkflow, PassSettings, PlanLine, ThumbOrPreview } from './parts';
import { useInMore } from '../task/more';
import { PromptPager } from '../detail/prompt';
import { keepsOrChanges } from './promptNow';
import { usePlan } from './usePlan';
import { OpenedWindows, openedWindows, useDraft } from '../task/opened';

/** The workflows to choose from: the image's own, ours, then the user's under Custom. */
function workflowsOf(t: GenTemplate, name: (w: GenTemplate['workflows'][number]) => string) {
  const item = (w: GenTemplate['workflows'][number]) => ({ value: w.name, label: name(w), disabled: !!w.error && w.name !== t.workflow });
  const custom = t.workflows.filter(w => w.custom), rest = t.workflows.filter(w => !w.custom);
  if (!custom.length) return rest.map(item);
  const ours = rest.filter(w => w.name !== 'own');
  return [...rest.filter(w => w.name === 'own').map(item), ...(ours.length ? [{ group: 'ComfyShelf', items: ours.map(item) }] : []), { group: 'Custom', items: custom.map(item) }];
}
const wfLabel = (w: { name: string; error: string | null; label?: string | null }, word = 'image') => w.label ? w.label : w.name === 'own' ? `This ${word}'s` : w.name.startsWith('file:') ? w.name.slice(5).replace(/^.*\//, '') + ' (file)'
  : w.name + (w.error ? ` (${w.error})` : '');

const ownOf = (word: string) => `Each ${word}'s own`;
type Field = 'positive' | 'g' | 'l' | 'negative';
type Step = 'face' | 'hands' | 'people' | 'textures' | 'upscale';
const STEPS: [Step, string][] = [['face', 'Face'], ['hands', 'Hands'], ['people', 'People'], ['textures', 'Textures'], ['upscale', 'Upscale']];
type Adds = Partial<Record<Field, { before?: string; after?: string }>>;

function Window({ src, closer, onDone }: { src: GenSource; closer: React.MutableRefObject<() => void>; onDone: () => void }) {
  const seedDefaults = useSeedDefaults();
  const [had, saveDraft] = useDraft<Draft>();  // this window as it was before the page was read again
  const total = useGalleryPage(p => p.total), inGallery = ui().tab === 'gallery';
  const sel = src.images || [];
  const withJobs = sel.length && src.tasks?.length ? src.tasks : [];  // images being made, picked with the images: their jobs
  const options = src.image != null && !src.task ? scopes(sel.length + withJobs.length, total, inGallery, isVideo(galleryItems().find(c => c.id === src.image)?.path) ? 'video' : 'image') : [];
  const [scope, setScope] = useState<Scope>(had?.scope ?? (sel.length > 1 || withJobs.length ? 'sel' : 'one'));
  // what its images get (the attributes given at creation: collection, tags...): each takes its source's (an image's,
  // a job's); only what is changed here goes to all. From nothing: the gallery's, when its filters pick some
  const blank = src.image == null && !src.prompt && !src.task && !src.tasks?.length;
  const [given, setGiven] = useState<Values>(() => had?.given ?? (blank ? fromFilters(known(), ui().f) : {}));
  const jobs = !sel.length && (src.tasks?.length || 0) > 1 ? src.tasks! : null;  // jobs selected in the Queue tab
  const batch = scope !== 'one' || !!jobs;

  const [pick, setPick] = useState(had?.pick ?? { model: '', workflow: src.workflow ?? '', shelfFirst: false, by: (src.workflow ? 'workflow' : null) as null | 'model' | 'workflow' });
  // the workflow the window first opened with: sent with each change, so the window keeps its kind and, for a
  // template (a menu entry), its family (generate.template_info)
  const origin = useRef(had?.origin ?? '');
  const params = useMemo(() => ({ image: src.image, prompt: src.prompt, task: src.task, blank, model: pick.model, workflow: pick.workflow,
    shelf_first: pick.shelfFirst, origin: origin.current }), [src, pick, blank]);
  const tq = useGenTemplate(params);
  const t = tq.data && !tq.isPlaceholderData ? tq.data : null;  // the template for the current pick
  const shown = tq.data;                                         // what the window shows (the previous one while the next loads)

  const [form, setForm] = useState<Form | null>(had?.form ?? null);
  const inMore = useInMore();
  const [rewrite, setRewrite] = useState<'positive' | 'g' | null>(null);  // the prompt helper, open on this field
  const [describe, setDescribe] = useState<'positive' | 'g' | null>(null);  // the picture described, into this field
  const [start, setStart] = useState<string | null>(null);  // Start from's choice (null: the window's own)
  const [promptPage, setPromptAt] = useState(0);  // which of the workflow's prompts is shown (0: the main one)
  const [formOf, setFormOf] = useState<GenTemplate | null>(null);  // the template the form was last made to fit
  const base = useRef<Form | null>(had?.base ?? null), baseT = useRef<GenTemplate | null>(had?.baseT ?? null), family = useRef(had?.family ?? '');
  const kept = useRef(new Map<string, Kept>(had?.kept.map(([m, k]) => [m, { ...k, touched: new Set(k.touched) }])));   // what was changed for each model tried, while this task is open
  const filledParts = useRef(new Set<string>(had?.filledParts));  // the parts whose words were filled in from the video's (length.ts)
  const secondsNext = useRef<number | null>(null);  // the length asked for, for the template that makes it in one go
  const [group, setGroup] = useState(had?.group ?? src.workflow?.split('?family=')[1] ?? '');          // the family (or a line of one) the models are narrowed to; '': any
  const touched = useRef(new Set<string>(had?.touched)), seedPicked = useRef(had?.seedPicked ?? false);
  const [batchModel, setBatchModel] = useState(had?.batchModel ?? !!src.workflow);  // batch: one model for all (else each image's own); a template is for all
  const [adds, setAdds] = useState<Adds>(had?.adds ?? {});           // batch: text before and after each image's own prompt
  const [sound, setSound] = useState<Sound | null>(had?.sound ?? null);  // the sound file given to a workflow that takes one
  // a batch made with a template (Convert to video): one workflow for all, of its own family, so the images' LoRAs are
  // not its own; it takes the LoRAs listed here
  const forAll = (x: GenTemplate) => batch && batchModel && x.workflow.startsWith('template:');

  // a template arrived: the first one fills the window; the next ones (another model or workflow) keep what you set
  useEffect(() => {
    if (!t || (t.problem && !t.comfy.ok)) return;  // the workflow could not be read yet (the engine busy): the form waits for it
    if (!base.current) {
      origin.current = t.origin ?? '';
      const f = formFrom(t, seedDefaults);
      base.current = f; baseT.current = t;
      if (blank) seedPicked.current = true;  // no seed to keep: random ones, or the one that came along
      setForm(src.fill ? filled(t, f, src.fill, touched.current) : f);
      // the model a picture names, when a model here has that name (with or without its folder and extension)
      const named = src.fill?.model?.toLowerCase(), here = named ? t.models.flatMap(g => g.files).find(m => shortName(m.file).toLowerCase() === named || m.file.toLowerCase() === named) : null;
      if (here && here.file !== t.model) setPick(p => ({ ...p, model: here.file, by: 'workflow' }));  // (the settings that came along are for that model: they stay)
    } else {
      const was = family.current;  // read now: by the time the form is worked out, it already names the new family
      const byModel = pick.by === 'model' && !!formOf, other = !!formOf && formOf.model !== t.model;
      if (form && formOf && other) kept.current.set(formOf.model, keep(formOf, form, touched.current));
      const back = byModel && other ? kept.current.get(t.model) : undefined;
      if (form) {  // worked out here, once: it also says what is still changed by hand (touched)
        const next = carry(t, form, was, byModel, touched.current, formOf);
        const made = back ? changesAgain(t, next, back, touched.current) : next;
        const moved = t.length && formOf?.length && t.workflow !== formOf.workflow;
        if (moved && secondsNext.current != null && 'seconds' in made.settings) { made.settings.seconds = secondsNext.current; touched.current.add('set:seconds'); }
        secondsNext.current = null;
        setForm(moved ? lengthened(t, made, touched.current, filledParts.current) : made);
      }
    }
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
        loras: form.lorasMode === 'own' && !forAll(t) ? null : lorasOut(form.loras, t.lora_clip),
        loras_mode: form.lorasMode === 'add' && !forAll(t) ? 'add' as const : 'set' as const,
        seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count, enhance: t.can_enhance ? form.enhance as Step[] : [],
        sound: t.sound ? sound?.id ?? null : null, owner: src.owner?.id ?? null,
      };
    }
    return {
      image_id: t.image_id, task_id: t.task_id, blank, model: t.model, workflow: t.workflow,
      prompt: p.editable ? (p.kind === 'gl' ? { g: form.prompt.g, l: form.prompt.l, negative: form.prompt.negative } as Record<string, string> : { positive: form.prompt.positive, negative: form.prompt.negative }) : null,
      size: t.resizable ? form.size : null, settings: form.settings, loras: lorasOut(form.loras, t.lora_clip),
      seed_mode: seeds.mode, seed_spec: seeds.spec, count: seeds.count, enhance: t.can_enhance ? form.enhance as Step[] : [],
      sound: t.sound ? sound?.id ?? null : null, owner: src.owner?.id ?? null,
    };
  }, [t, form, batch, batchModel, blank, adds, sound]);  // eslint-disable-line react-hooks/exhaustive-deps

  // anything changed from the image: "this same seed" is for comparing. Unchanged, it would be the image itself: other seeds then.
  const changed = useMemo(() => {
    const t = tq.data;  // as shown: also while it is read again (a window put aside, its template asked for once more)
    if (!t || !form || !base.current || !baseT.current) return false;
    if (batch) return batchModel || Object.keys((req as any)?.settings || {}).length > 0 || (req as any)?.loras?.length > 0
      || !!(req as any)?.prompt || !!(req as any)?.prompt_add || !!(req as any)?.size;
    const b = base.current, bt = baseT.current;
    return t.workflow !== 'own' || t.model !== bt.model || promptChanged(t, form, bt) || (t.resizable && (form.size[0] !== b.size[0] || form.size[1] !== b.size[1]))
      || bt.settings.some(x => form.settings[x.key] !== x.value) || !sameLoras(form.loras.filter(l => l.name), bt.loras);
  }, [tq.data, form, batch, batchModel, req]);
  useEffect(() => {
    if (!form || seedPicked.current || !t?.seedable) return;
    const mode = changed ? 'same' : 'random';
    if (form.seeds.mode !== mode) setForm(f => f && { ...f, seeds: { ...f.seeds, mode } });  // over the form as it stands then (a new model's settings may just have arrived)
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
  // what the new images take from their source (a batch: what all have; null where they differ)
  const fromSource = (batch ? common?.attributes : shown?.attributes) as Record<string, unknown> | undefined;
  const [sourceValues, varies] = useMemo(() => {
    const all = Object.entries(fromSource ?? {});
    return [Object.fromEntries(all.filter(([, v]) => v != null)), all.filter(([, v]) => v == null).map(([k]) => k)] as const;
  }, [fromSource]);
  // the collection, tags... are the prompt's: with the source's prompt kept they are shown, locked (a change would
  // change every image of that prompt); an edited prompt is a new one, given what the fields hold
  const promptEdited = useMemo(() => blank || (!!t && !!form && !!baseT.current && (batch
    ? !!(req as { prompt?: unknown } | null)?.prompt || !!(req as { prompt_add?: unknown } | null)?.prompt_add
    : promptChanged(t, form, baseT.current))), [t, form, batch, req, blank]);
  const labels: { attributes?: Values } = !promptEdited ? {} : batch ? (Object.keys(given).length ? { attributes: given } : {})
    : { attributes: { ...sourceValues, ...given } };
  // what the chosen Then enhance steps lack (a detector, a node pack): offered with the workflow's own missing files
  const stepNeeds = t && form && t.can_enhance ? [...new Map(form.enhance.flatMap(st => t.enhance_needs?.[st] ?? []).map(m => [m.name, m])).values()] : [];
  const blocked = !t || !!t.problem || t.missing.length + (t.nodes?.length ?? 0) + stepNeeds.filter(m => !m.optional).length > 0 || !t.comfy.ok;
  const { plan, planError, checking, setPlanError, again } = usePlan(body, blocked);

  // queueing; pressed while another model loads, it queues that one
  // sent: the form as it was when everything it asks for was queued. Until the form changes there is nothing more to queue
  const [sending, setSending] = useState(false), [sentKey, setSentKey] = useState<string | null>(had?.sentKey ?? null);
  const sent = useRef<string | null>(had?.sentKey ?? null), pending = useRef<boolean | null>(null);
  const send = async (front: boolean) => {
    if (tq.isFetching) { pending.current = front; return; }
    if (blocked || sending || !body) return;
    setSending(true);
    const key = JSON.stringify(body);
    try {
      if (promptEdited && !batch && !await keepsOrChanges(body, labels.attributes ?? {})) return;
      const r = await ok(client.POST('/api/gen/submit', { body: { ...body, ...labels, front } }));
      asked(r, 'job', jobs ? 'job' : tq.data?.source_video ? 'video' : 'image', front);
      sent.current = key;
      if (!r.failed) setSentKey(key);  // all of it is queued, or going to be: done, until the form changes
      if (!r.adding) again();  // what's new now
    } catch (e) { setPlanError(errorText(e)); }
    finally { setSending(false); }
  };
  const done = !sending && !!body && sentKey === JSON.stringify(body);  // queued as it is: the button stays done while the plan is read again
  // ...once the form fits it: sent a render earlier, it would be the form of the model before
  useEffect(() => { if (!tq.isFetching && t && formOf === t && pending.current != null) { const f = pending.current; pending.current = null; send(f); } }, [tq.isFetching, t, formOf]);  // eslint-disable-line react-hooks/exhaustive-deps

  // kept with the window, so it is as it was left when the browser unloads the page and reads it again (task/drafts.ts)
  useEffect(() => {
    if (!form || !base.current || !baseT.current) return;
    saveDraft(!changed && !touched.current.size && !sentKey ? undefined : { scope, given, pick, origin: origin.current, form, base: base.current, baseT: slim(baseT.current),
      family: family.current, kept: [...kept.current].map(([m, k]) => [m, { ...k, touched: [...k.touched] }]), filledParts: [...filledParts.current], group,
      touched: [...touched.current], seedPicked: seedPicked.current, batchModel, adds, sound, sentKey });
  }, [form, changed, scope, given, pick, group, batchModel, adds, sound, sentKey, saveDraft]);

  // closing by hand: changes made (prompt, model, settings...) would be lost, so ask first
  const close = async () => {
    if (changed && sent.current !== JSON.stringify(body)
      && !await ask({ title: 'Discard your changes?', message: 'Your changes to the prompt, model and settings will be lost.', action: 'Discard', danger: true, cancel: 'Keep editing' })) return;
    onDone();
  };
  closer.current = close;

  const touch = (k: string) => touched.current.add(k);
  const setF = (f: (x: Form) => Form) => setForm(x => x && f(x));
  const reload = (p: Partial<typeof pick>) => setPick(x => ({ ...x, ...p }));
  const storedLoras = useStoredOnly(form?.loras.map(l => l.name) ?? []);  // LoRAs picked here that only the archive or backup has

  if (!shown || !form) return <>
    <DialogHeader title="New task" onClose={onDone} />
    <DialogBody>{tq.error ? <Notice>{errorText(tq.error)}</Notice>
      : shown?.problem && !shown.comfy.ok ? <Notice>{shown.problem} Trying again…</Notice> : <Text c="dimmed">Loading…</Text>}</DialogBody>
  </>;

  const tt = shown, p = tt.prompt, word = tt.source_video ? 'video' : 'image', OWN = ownOf(word);

  const n = batch ? (ids?.length ?? 0) + (scope === 'sel' ? withJobs.length : 0) : 1;
  const sub = jobs ? `${jobs.length} jobs` : tt.task_id ? 'from a ComfyUI job' : blank ? `a new ${tt.kind?.endsWith('v') ? 'video' : 'image'}` : batch ? `${n} ${word}s` : `From ${word} #${tt.image_id}`;
  const setPrompt = (k: 'positive' | 'g' | 'l' | 'negative', v: string, gl = false) => {
    if (gl) touch('prompt:gl');
    setF(f => ({ ...f, prompt: k === 'positive' ? { ...f.prompt, positive: v, g: v, l: v } : { ...f.prompt, [k]: v } }));
  };
  // Start from: where the prompt comes from, chosen, then applied (the image's own words, nothing, a rewrite of them,
  // or a description of its picture); the last two open the prompt helper's window
  const fromImage = p.from_image ?? '', picture = !!tt.image_id && !tt.source_video;
  const inParts = tt.parts?.written ? tt.parts.value : 0;
  const starts = [
    ...(fromImage ? [{ value: 'image', label: `The ${word}'s prompt` }] : []),
    { value: 'empty', label: 'Empty' },
    // a prompt written in parts (a long video made a part at a time): the helper splits a story into them
    ...(inParts ? [{ value: 'split', label: `Split a story into ${inParts} parts...` }] : [{ value: 'rewrite', label: 'Rewrite...' }]),
    ...(picture ? [{ value: 'describe', label: 'Describe the picture...' }] : []),
  ];
  const startWith = starts.some(o => o.value === start) ? start! : inParts ? 'split' : 'rewrite';
  const applyStart = (k: 'positive' | 'g', gl: boolean) => {
    if (startWith === 'image') setPrompt(k, fromImage, gl);
    else if (startWith === 'empty') setPrompt(k, '', gl);
    else if (startWith === 'describe') setDescribe(k);
    else setRewrite(k);
  };
  const prompt = (k: 'positive' | 'g' | 'l' | 'negative', label: string, rows: [number, number], gl = false) => <>
    <SectionTitle as="h4" extra={k === 'positive' || k === 'g'
      ? <Group gap={6} wrap="nowrap">
        <Dropdown size="xs" w={190} data={starts} value={startWith} onChange={v => setStart(v)} aria-label="Start from" title="Start from" />
        <GhostButton size="compact-xs" onClick={() => applyStart(k, gl)}>Apply</GhostButton>
      </Group> : undefined}>{label}</SectionTitle>
    <TextOf multiline weighs size="sm" minRows={k === 'positive' && inParts ? 8 : rows[0]} maxRows={k === 'positive' && inParts ? 24 : rows[1]} value={form.prompt[k]} name={label}
      onChange={v => setPrompt(k, v, gl)} placeholder={(k === 'positive' || k === 'g') && p.starts_empty ? fromImage : undefined} />
  </>;
  // a batch's prompt field: what all have, editable for all; or "Varies", with text to add before or after each one's own
  const batchPrompt = (k: Field, label: string, rows: [number, number]) => {
    const mine = touched.current.has('prompt:' + k), cv = common?.prompt[k];
    const add = adds[k] ?? {};
    const addText = async (where: 'before' | 'after') => {
      const text = await askText({ title: `${where === 'before' ? 'Prepend to' : 'Append to'} ${label.toLowerCase()}`, action: where === 'before' ? 'Prepend' : 'Append',
        message: `The text is added ${where === 'before' ? 'before' : 'after'} each ${word}'s own ${label.toLowerCase()}.`,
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
      {cv != null
        ? <TextOf multiline weighs size="sm" minRows={rows[0]} maxRows={rows[1]} value={mine ? form.prompt[k] : cv} name={label}
            onChange={v => { touch('prompt:' + k); setF(f => ({ ...f, prompt: { ...f.prompt, [k]: v } })); }} />
        : <>
          <div title={VARIES_TIP}><TextOf multiline weighs size="sm" minRows={mine ? rows[0] : 1} maxRows={rows[1]} value={mine ? form.prompt[k] : ''} placeholder={VARIES} name={label}
            onChange={v => {  // typed: one prompt for all, in place of each one's own; emptied: each one's own again
              if (v) { touch('prompt:' + k); setAdds(a => { const out = { ...a }; delete out[k]; return out; }); } else touched.current.delete('prompt:' + k);
              setF(f => ({ ...f, prompt: { ...f.prompt, [k]: v } }));
            }} /></div>
          {!mine && <><Group gap={6} mt={4}>
            <Button size="compact-xs" onClick={() => addText('before')}>Prepend...</Button>
            <Button size="compact-xs" onClick={() => addText('after')}>Append...</Button>
          </Group>
          {(['before', 'after'] as const).filter(w => add[w]).map(w => <Group key={w} gap={6} mt={4} wrap="nowrap">
            <Text size="xs" c="dimmed" style={{ whiteSpace: 'nowrap' }}>{w === 'before' ? 'Before:' : 'After:'}</Text>
            <Text size="xs" truncate="end" title={add[w]}>{add[w]}</Text>
            <IconButton icon="close" size="sm" label={`Remove the text ${w} the ${label.toLowerCase()}`} tip="Remove" onClick={() => drop(w)} />
          </Group>)}</>}
        </>}
    </>;
  };
  // a workflow with more than one prompt (two passes, a video's parts): one at a time; the others' words are settings
  // of type text, by prompt, so a batch shares or varies them as any setting
  const names = tt.prompt_names ?? [], promptAt = Math.min(promptPage, Math.max(0, names.length - 1));
  const numbers = tt.settings.filter(x => x.type !== 'text' && !(tt.length && x.key === 'seconds'));  // the Settings section's: the prompts' words are shown with the prompt
  // the settings as fields: a split schedule's by pass. Those the user keeps in More settings are in its own window.
  const fields = (list: typeof numbers) => !list.length ? null : (tt.passes ?? 1) > 1
    ? <PassSettings settings={list} passes={tt.passes!}
        shown={k => !batch || touched.current.has('set:' + k) ? form.settings[k] : common?.settings[k] ?? null}
        onChange={(keys, v) => { keys.forEach(k => touch('set:' + k)); setF(f => ({ ...f, settings: { ...f.settings, ...Object.fromEntries(keys.map(k => [k, v])) } })); }} />
    : list.map(x => <SettingField key={x.key} x={x} batch={batch} value={form.settings[x.key]} set={touched.current.has('set:' + x.key)} all={common?.settings[x.key]}
        onChange={v => { touch('set:' + x.key); setF(f => ({ ...f, settings: { ...f.settings, [x.key]: v } })); }} />);
  const changedMore = numbers.filter(x => inMore(x.key) && touched.current.has('set:' + x.key) && (batch || form.settings[x.key] !== x.value)).length;
  const shownSetting = (k: string) => !batch || touched.current.has('set:' + k) ? form.settings[k] : common?.settings[k] ?? null;
  const otherPrompt = (name: string) => tt.settings.filter(x => x.type === 'text' && x.prompt === name).map(x => {
    const v = shownSetting(x.key);
    return <Fragment key={x.key}><SectionTitle as="h4">{x.label}</SectionTitle>
      <TextOf multiline weighs size="sm" minRows={x.role === 'negative' ? 2 : 4} maxRows={x.role === 'negative' ? 6 : 10} value={v ?? ''} placeholder={v == null ? 'Varies' : undefined}
        name={`${name}: ${x.label}`} onChange={t => { touch('set:' + x.key); filledParts.current.delete(name); setF(f => ({ ...f, settings: { ...f.settings, [x.key]: t } })); }} /></Fragment>;
  });
  const aside = <Stack gap={6}>
    <Group align="flex-start" gap="sm" wrap="nowrap" display={blank ? 'none' : undefined}>
      <ThumbOrPreview src={tt.thumb} />
      <Stack gap={8}>
        {!batch && <Text size="sm">seed {tt.seed ?? '—'}</Text>}
        <ScopePicker value={scope} onChange={setScope} options={options} />
      </Stack>
    </Group>
    {names.length > 1 && <PromptPager at={promptAt} names={names} onChange={setPromptAt} />}
    {promptAt > 0 ? <>
      {otherPrompt(names[promptAt])}
      {/* a part with no negative of its own uses the main one: shown here too, the same field */}
      {!tt.settings.some(x => x.type === 'text' && x.prompt === names[promptAt] && x.role === 'negative') && p.editable && p.negative_used
        && (batch ? batchPrompt('negative', 'Negative', [2, 6]) : prompt('negative', 'Negative', [2, 6]))}
    </> : batch ? (p.editable ? <>
        {p.kind === 'gl' ? <>{batchPrompt('g', 'Prompt G', [3, 8])}{batchPrompt('l', 'Prompt L', [2, 6])}</> : batchPrompt('positive', tt.prompt_label ?? 'Prompt', [4, 10])}
        {p.negative_used ? batchPrompt('negative', 'Negative', [2, 6]) : <SectionTitle as="h4" aside={`Not used by ${tt.family_label}`}>Negative</SectionTitle>}
      </> : <Text size="sm" c="dimmed" mt="sm">{p.wordless ? WORDLESS : `Each ${jobs ? 'job' : 'image'} keeps its own prompt. The prompt of this workflow cannot be changed.`}</Text>) : p.wordless
      ? <Text size="sm" c="dimmed" mt="sm">{WORDLESS}</Text> : !p.editable
      ? <><SectionTitle as="h4" aside="Read-only in this workflow">Prompt</SectionTitle><TextBlock>{p.positive}</TextBlock></>
      : <>
        {p.kind === 'gl' ? <>{prompt('g', 'Prompt G', [3, 8], true)}{prompt('l', 'Prompt L', [2, 6], true)}</> : prompt('positive', tt.prompt_label ?? 'Prompt', [4, 10])}
        {p.negative_used ? prompt('negative', 'Negative', [2, 6]) : <SectionTitle as="h4" aside={`Not used by ${tt.family_label}`}>Negative</SectionTitle>}
      </>}
    <SectionTitle as="h4" aside={!tt.lora_clip && form.loras.length > 0 ? 'This workflow has no CLIP strength' : undefined}>LoRAs</SectionTitle>
    {batch && !forAll(tt) && <Segmented size="xs" aria-label={`LoRAs for these ${word}s`} value={form.lorasMode}
      data={[{ value: 'own', label: jobs ? "Each job's own" : OWN }, { value: 'add', label: 'Add to each' }, { value: 'set', label: 'Same for all' }]}
      onChange={m => {
        touch('loras');
        setF(f => ({ ...f, lorasMode: m as Form['lorasMode'], loras: m === 'set' ? (common?.loras ?? tt.loras).map(l => ({ ...l })) : [] }));  // the same for all: starts from what they share, else from this image's
      }} />}
    {batch && form.lorasMode === 'own' && !forAll(tt)
      ? <Text size="sm" c="dimmed">{common?.loras ? (common.loras.length ? common.loras.map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') : 'None') : 'Varies'}</Text>
      : <LoraList value={form.loras} names={tt.lora_names} clip={tt.lora_clip}
          quick={tt.lora_suggested.map(q => ({ label: q.label, name: q.file ?? null, strength: q.strength }))}
          onChange={v => { touch('loras'); setF(f => ({ ...f, loras: v.map(l => ({ name: l.name, strength: l.strength, clip: l.clip ?? null, needed: l.needed })) })); }}
          onCommit={v => { touch('loras'); setF(f => ({ ...f, loras: v.map(l => ({ name: l.name, strength: l.strength, clip: l.clip ?? null, needed: l.needed })) })); }} />}
  </Stack>;
  const own = batch && !batchModel, modelNow = own ? common?.model ?? '' : tt.model;
  const groupNow = tt.models.some(g => g.key === group) ? group : '';
  const pickModel = (v: string | null) => {
    const stays = /^(file|template):/.test(tt.workflow) ? tt.workflow : '';  // an opened file or a template stays: the model goes into it
    if (!v) { setBatchModel(false); reload({ model: '', workflow: stays, by: 'model' }); return; }
    setBatchModel(true);
    // another model may mean another family and workflow; away from the image's own workflow, stay away. One tried
    // before comes back with the workflow it had
    reload({ model: v, workflow: kept.current.get(v)?.workflow ?? stays, shelfFirst: tt.workflow !== 'own', by: 'model' });
  };
  // the workflow follows the model, so it waits in More settings (a choice in Settings), but not where it is what is
  // wrong, or a file opened here, which can be saved
  const workflowInMore = inMore('workflow') && !tt.problem && !tt.workflow.startsWith('file:');
  const template = tt.workflow.startsWith('template:') ? tt.workflows.find(w => w.name === tt.workflow)?.label : null;  // which one the window is of
  const workflowRow = <FormRow label="Workflow">
    <Group gap={4} wrap="nowrap">
      <Dropdown aria-label="Workflow" style={{ flex: 1 }} disabled={own || tt.workflows.length < 2} value={own ? 'own' : tt.workflow}
        data={workflowsOf(tt, w => own && w.name === 'own' ? OWN : blank && w.name === 'own' ? 'Plain' : wfLabel(w, word))}
        onChange={v => reload({ model: pick.model || tt.model, workflow: v, shelfFirst: false, by: 'workflow' })} />
      {!batch && <OpenWorkflow onPick={path => reload({ model: pick.model || tt.model, workflow: 'file:' + path, by: 'workflow' })} />}
      {tt.workflow.startsWith('file:') && !tt.problem && <GhostButton
        onClick={async () => { try { const r = await ok(client.PUT('/api/workflows/shelve', { body: { path: tt.workflow.slice(5), family: tt.family } })); toast(`Workflow saved to ${tt.family_label}.`); refresh.workflows(); reload({ workflow: r.name }); } catch (e) { toastError(e); } }}>
        Save to {tt.family_label} workflows</GhostButton>}
    </Group>
  </FormRow>;
  return <>
    <DialogHeader title="New task" subtitle={src.owner ? `a picture for ${src.owner.label}` : template ? `${sub} · ${template}` : sub} onClose={close} />
    <DialogBody>
      <DialogLayout aside={aside} asideWidth="1fr" mainWidth="1.1fr">
        <FormGrid>
          <TaskNotices engine={tt.comfy} problem={tt.problem} warning={tt.warning} missing={[...tt.missing.map(neededModel), ...(tt.nodes ?? []), ...stepNeeds]} archived={[...new Set([...(tt.archived ?? []), ...storedLoras])]} onFilesChanged={() => refresh.workflows()} />
          {src.owner && <Hint>The pictures are made for {src.owner.label}. They are kept there, not in the gallery.</Hint>}
          {!src.owner && <CreateRows shown={sourceValues} varies={varies} changed={given} onChange={setGiven} locked={!promptEdited} />}
          {tt.models.length > 1 && <FormRow label="Family">
            <Dropdown aria-label="Family" value={groupNow} data={[{ value: '', label: 'Any' }, ...tt.models.map(g => ({ value: g.key, label: g.label }))]}
              onChange={v => {
                setGroup(v ?? '');
                const g = tt.models.find(x => x.key === v);
                if (g && !g.files.some(f => f.file === modelNow)) pickModel(g.files.find(f => kept.current.has(f.file))?.file ?? g.start);  // the one tried in it, else its own first
              }} />
          </FormRow>}
          <FormRow label="Model">
            <ComfySelect aria-label="Model" value={modelNow} auto={batch && !tt.workflow.startsWith('template:') ? OWN : undefined}
              data={tt.models.filter(g => !groupNow || g.key === groupNow).map(g => ({ group: g.label, items: g.files.map(f => ({ value: f.file, label: f.label })) }))}
              onChange={v => pickModel(v)} />
          </FormRow>
          {!workflowInMore && workflowRow}
          {tt.length && !own && <LengthRow key={tt.length.one_go} length={tt.length} parts={tt.parts?.value ?? null} seconds={shownSetting('seconds') as number | null}
            onChange={(way, s) => {
              const next = workflowFor(tt.length!, way, s);
              if (next === tt.workflow) { touch('set:seconds'); setF(f => ({ ...f, settings: { ...f.settings, seconds: s } })); return; }
              secondsNext.current = way === 'one_go' ? s : null;
              reload({ model: pick.model || tt.model, workflow: next, by: 'workflow' });
            }} />}
          {tt.sound && <SoundRow value={sound} onChange={setSound} />}
          {tt.parts && !tt.length && (() => {
            // a long video made in parts: their number makes its length (the template is built again with them)
            const ps = tt.parts, base = tt.workflow.split('?parts=')[0];
            const seconds = Math.round((ps.first + (ps.value - 1) * ps.step) / ps.fps);
            return <FormRow label="Parts"><Group gap={8} wrap="nowrap">
              <NumberField kind="int" w={90} min={ps.min} max={ps.max} value={ps.value} aria-label="Parts"
                onChange={v => { const n = Math.round(Number(v)); if (n >= ps.min && n <= ps.max && n !== ps.value) reload({ model: pick.model || tt.model, workflow: `${base}?parts=${n}`, by: 'workflow' }); }} />
              <Text size="sm" c="dimmed">{seconds >= 60 ? `${Math.floor(seconds / 60)} min ${seconds % 60} s` : `${seconds} s`}</Text>
            </Group></FormRow>;
          })()}
          {tt.resizable && (() => {
            // a batch: what all have, or Varies; a change sets it for all (its other side from what all have, if they do)
            const mine = !batch || touched.current.has('size'), shownSize = mine ? form.size : common?.size ?? null;
            const put = (i: 0 | 1, v: unknown) => {
              const start = mine ? form.size : (common?.size as [number, number] | null) ?? [0, 0];
              touch('size'); setF(f => { const s: [number, number] = [start[0], start[1]]; s[i] = Number(v) || start[i]; return { ...f, size: s }; });
            };
            return <FormRow label="Size"><Group gap={6} wrap="nowrap" title={shownSize ? undefined : VARIES_TIP}>
              <NumberField kind="size" w={110} value={shownSize?.[0] ?? ''} placeholder={shownSize ? undefined : VARIES} aria-label="Width" onChange={v => put(0, v)} /> ×
              <NumberField kind="size" w={110} value={shownSize?.[1] ?? ''} placeholder={shownSize ? undefined : VARIES} aria-label="Height" onChange={v => put(1, v)} /></Group></FormRow>;
          })()}
          {tt.can_enhance && (() => {
            // Then enhance: steps after the generation, in the same job; none unless chosen. What it makes is said here
            const on = form.enhance, scale = tt.enhance_scale ?? {}, grow = on.reduce((k, st) => k * (scale[st] ?? 1), 1);
            const was = tt.enhanced_as ?? [], same = was.length > 0 && was.length === on.length && was.every(st => on.includes(st));
            const size = tt.resizable ? form.size : tt.size;
            return <FormRow label="Then enhance" tip="Steps run on each new image, in the same job, with their settings from Settings > Enhance. The image gets larger with Textures and Upscale.">
              <Group gap={8} wrap="wrap">
                <ChipGroup options={STEPS} value={on} label="Then enhance" onChange={v => setF(f => ({ ...f, enhance: v }))} />
                {was.length > 0 && !same && <GhostButton title="The steps the image was enhanced with" onClick={() => setF(f => ({ ...f, enhance: [...was] }))}>As the image was</GhostButton>}
              </Group>
              {on.length > 0 && <Hint>{grow !== 1 && size.every(n => n > 0)
                ? `${size[0]}×${size[1]}, enhanced to ${Math.round(size[0] * grow)}×${Math.round(size[1] * grow)}` : 'Same size'}</Hint>}
            </FormRow>;
          })()}
          {fields(numbers.filter(x => !inMore(x.key)))}
          <FormRow full><MoreSettings changed={changedMore}>{[workflowInMore && <Fragment key="workflow">{workflowRow}</Fragment>, fields(numbers.filter(x => inMore(x.key)))].filter(Boolean)}</MoreSettings></FormRow>
          <FormRow full>{tt.seedable
            ? <SeedsPicker value={form.seeds} each={batch} note={`Finished ${word}s are skipped`} same={batch ? `This same seed (${common?.seed ?? 'various'})` : blank ? '' : `This same seed (${tt.seed})`}
                onPick={() => { seedPicked.current = true; }} onChange={v => setF(f => ({ ...f, seeds: v }))} />
            : <Text size="sm" c="dimmed">This workflow has no seed. One job will be queued.</Text>}</FormRow>
        </FormGrid>
      </DialogLayout>
    </DialogBody>
    <QueueFooter onClose={close} onQueue={f => { if (!done) void send(f); }} onEscape={() => { if (!useSession.getState().alias) close(); }} minWidth={150}
      status={<PlanLine plan={plan} error={planError} checking={checking}
        can={(f, use) => (!batch || batchModel) && f === tt.model && tt.models.some(g => g.files.some(m => m.file === use))}
        onUse={use => reload({ model: Object.values(use)[0], by: 'model' })} />}
      why={t ? whyBlocked({ engine: t.comfy.ok, problem: t.problem, missing: t.missing.length + (t.nodes?.length ?? 0) + stepNeeds.filter(m => !m.optional).length }) : null}
      busy={sending} disabled={blocked || done || (!!plan && !plan.send) || (!plan && !checking)}
      label={done ? 'Nothing new' : plan && !checking ? plan.send ? `Queue ${plural(plan.send, 'job')}` : 'Nothing new' : 'Queue'} />
    {rewrite && <RewriteWindow opened text={form.prompt[rewrite] || fromImage} family={tt.family} parts={inParts || undefined} onUse={v => setPrompt(rewrite, v, rewrite === 'g')} onClose={() => setRewrite(null)} />}
    {describe && tt.image_id && <RewriteWindow opened text="" family={tt.family} picture={{ id: tt.image_id, video: (tt.kind ?? '').endsWith('v') }}
      onUse={v => setPrompt(describe, v, describe === 'g')} onClose={() => setDescribe(null)} />}
  </>;
}

const windows = openedWindows<GenSource>('new-task');

/** Closes the New task window shown (a failure inside it: its report's Close). */
export const closeNewTask = windows.closeShown;

/** In place of the prompt, for a workflow that takes none. */
const WORDLESS = 'This workflow takes no prompt. The picture says what to make.';

export function NewTask() {
  const src = useSession(x => x.gen), set = useSession(x => x.set);
  return <OpenedWindows of={windows} title="New task" req={src} clear={() => set({ gen: null })}>
    {(it, done, closer) => <NewTaskWindow src={it} done={done} closer={closer} />}
  </OpenedWindows>;
}

function NewTaskWindow({ src, done, closer }: { src: GenSource; done: () => void; closer: React.MutableRefObject<(() => void) | null> }) {
  const own = useRef<() => void>(done);  // closing asks first when changes would be lost
  closer.current = () => own.current();
  return <Dialog opened onClose={() => own.current()} size={980} closeOnEscape={false}>
    <Window src={src} closer={own} onDone={done} />
  </Dialog>;
}
