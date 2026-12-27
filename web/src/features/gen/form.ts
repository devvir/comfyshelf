// The New task window's form: what it holds, how it starts from a template, what it keeps when the model or the
// workflow changes, and how it takes what came along from elsewhere. No window here: only the rules.
import type { GenTemplate } from '../../api/types';
import type { GenFill } from '../../store/session';
import type { Scope } from '../../lib/scope';
import type { Seeds } from '../../ui';

export interface Form {
  prompt: { positive: string; g: string; l: string; negative: string };
  size: [number, number];
  settings: Record<string, any>;  // batch: only the ones set for all
  loras: Lora[];                  // the workflow's LoRAs as they will be (a batch: those added to each image's own, or in their place)
  lorasMode: 'own' | 'add' | 'set';  // a batch: each image's own LoRAs, these added to them, or these for all
  seeds: Seeds;
  enhance: string[];              // Then enhance: the steps run after the generation, in the same job (none unless chosen)
}
export type Lora = { name: string; strength: number; clip: number | null; needed?: boolean };
export const sameLoras = (a: Lora[], b: Lora[]) => a.length === b.length && a.every((l, i) => l.name === b[i].name && l.strength === b[i].strength && (l.clip ?? null) === (b[i].clip ?? null));
/** The list as the server takes it: rows still without a LoRA left out; no clip strength where the workflow has no place for one. */
export const lorasOut = (ls: Lora[], clip: boolean) => ls.filter(l => l.name).map(l => ({ name: l.name, strength: l.strength, clip: clip ? l.clip : null }));

export function formFrom(t: GenTemplate, seeds: Seeds): Form {
  return { prompt: { positive: t.prompt.positive, g: t.prompt.g, l: t.prompt.l, negative: t.prompt.negative }, size: [t.size[0], t.size[1]],
    settings: Object.fromEntries(t.settings.map(x => [x.key, x.value])), loras: t.loras.map(l => ({ ...l })), lorasMode: 'own', seeds, enhance: [] };
}

/** What a setting is, the same in another workflow: a prompt's words by the prompt's name ("Part 2 prompt") and
 * role, since their keys name nodes, which differ when a workflow is built again (more parts); else its key. */
const sameAs = (x: GenTemplate['settings'][number]) => x.prompt ? `prompt:${x.prompt}:${x.role}:${x.label}` : x.key;
const allows = (x: GenTemplate['settings'][number], v: unknown) => v !== undefined && !Number.isNaN(v) && (x.type !== 'select' || (x.options || []).includes(v as string));

/** What the task becomes with another model or workflow. The words, the size and the seeds typed go along. The other
 * settings changed by hand go along too, unless a model brought a workflow of its own (a turbo model's 4 steps are
 * wrong for the base model): then they start as that model needs them. Nothing left as it was is carried: each
 * workflow has its own steps, CFG and LoRAs. touched: what was changed by hand, kept true to the new form. */
export function carry(t: GenTemplate, was: Form, wasFamily: string, byModel: boolean, touched: Set<string>, before?: GenTemplate | null): Form {
  const kin = wasFamily === t.family, alike = !byModel || (kin && t.workflow === before?.workflow);
  const mine = new Set(touched), f = formFrom(t, was.seeds);
  if (mine.has('loras') && kin && alike) { f.loras = was.loras; f.lorasMode = was.lorasMode; }  // another family: no LoRA of the one before fits
  else touched.delete('loras');
  for (const k of mine) if (k.startsWith('set:')) touched.delete(k);
  const keyWas = new Map((before?.settings ?? []).map(x => [sameAs(x), x.key]));  // a setting here: its key in the workflow before
  for (const x of t.settings) {
    const old = keyWas.get(sameAs(x)) ?? x.key;
    if (!mine.has('set:' + old) || !(alike || x.prompt) || !allows(x, was.settings[old])) continue;
    f.settings[x.key] = was.settings[old];
    touched.add('set:' + x.key);  // still yours, under its new key
  }
  if (mine.has('size') && t.resizable && was.size.every(n => n > 0)) f.size = was.size;
  if (t.can_enhance) f.enhance = was.enhance;  // chosen steps stay with another model, where it can be enhanced
  if (t.prompt.editable) {  // the typed prompt, into the new workflow's shape (one text, or G and L)
    const p = was.prompt, text = mine.has('prompt:gl') ? (p.g === p.l || !p.l ? p.g : `${p.g}, ${p.l}`) : p.positive;
    f.prompt = { positive: text, g: mine.has('prompt:gl') ? p.g : text, l: mine.has('prompt:gl') ? p.l : text, negative: p.negative };
  }
  return f;
}

/** What was changed for one model while the task is open: found again when that model is picked again. */
export interface Kept { workflow: string; form: Form; touched: Set<string> }
const OF_MODEL = (k: string) => k.startsWith('set:') || k === 'size' || k === 'loras';
export const keep = (t: GenTemplate, form: Form, touched: Set<string>): Kept => ({ workflow: t.workflow, form, touched: new Set([...touched].filter(OF_MODEL)) });

/** All a New task window holds, to be as it was left when the page is read again (task/drafts.ts). */
export interface Draft {
  scope: Scope; given: Record<string, any>; pick: { model: string; workflow: string; shelfFirst: boolean; by: null | 'model' | 'workflow' }; origin: string;
  form: Form; base: Form; baseT: GenTemplate; family: string; kept: [string, Omit<Kept, 'touched'> & { touched: string[] }][]; filledParts: string[]; group: string;
  touched: string[]; seedPicked: boolean; batchModel: boolean; adds: Record<string, { before?: string; after?: string }>; sound?: { id: string; label: string } | null; sentKey: string | null;
}
/** The template a window started from, with only what its form is compared with: the lists to choose from are large, and read again. */
export const slim = (t: GenTemplate): GenTemplate => ({ model: t.model, workflow: t.workflow, prompt: t.prompt, loras: t.loras,
  settings: t.settings.map(x => ({ key: x.key, value: x.value })) }) as unknown as GenTemplate;

/** The form with a model's own changes back. The words and the seeds are the task's: as they are now. */
export function again(t: GenTemplate, now: Form, kept: Kept, touched: Set<string>): Form {
  const f = { ...now, settings: { ...now.settings } }, had = kept.touched;
  for (const x of t.settings) {
    if (x.prompt || !had.has('set:' + x.key) || !allows(x, kept.form.settings[x.key])) continue;
    f.settings[x.key] = kept.form.settings[x.key]; touched.add('set:' + x.key);
  }
  if (had.has('size') && t.resizable) { f.size = kept.form.size; touched.add('size'); }
  if (had.has('loras')) { f.loras = kept.form.loras; f.lorasMode = kept.form.lorasMode; touched.add('loras'); }
  return f;
}

/** The form with what came along (GenFill): only what this workflow has a place for, and only values it knows. */
export function filled(t: GenTemplate, f: Form, fill: GenFill, touched: Set<string>): Form {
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

/** The prompt as the form has it is not the source's any more (so it is a new prompt, with values of its own). */
export function promptChanged(t: GenTemplate, form: Form, source: GenTemplate): boolean {
  if (!t.prompt.editable) return false;
  const p = source.prompt, f = form.prompt;
  const text = t.prompt.kind === 'gl' ? f.g !== p.g || f.l !== p.l : f.positive !== p.positive;
  return text || (!!p.negative_used && f.negative !== p.negative);
}
