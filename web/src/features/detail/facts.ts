// What the side panel says of an image or a job, in its groups: the model and sampling every file has, and what else
// was chosen for it (facts: app/facts.py), each row in the group the server names.
import { num } from '../../lib/format';
import type { KeyValue } from '../../ui';
import type { Fact } from '../../api/types';

type KV = KeyValue[];
/** What else was chosen, as the rows of one group. */
export const factsKv = (d: { facts?: Fact[] }, group: string): KV => (d.facts ?? []).filter(f => f.group === group).map(f => [f.label, f.value]);

const HEAD = ['kind', 'workflow'];  // over the model: what it does, and with which workflow
export const modelKv = (d: any): KV => { const more = factsKv(d, 'model'), loras = d.loras || []; return [
  ...more.filter(([k]) => HEAD.includes(String(k))),
  ['family', d.family_label || '—'],
  ['model', d.model_alias || d.model || '—', d.model_alias ? d.model : ''],
  ['loras', loras.map((l: any) => `${l.alias || l.name} (${num(l.strength)})`).join('\n') || '—',
    loras.some((l: any) => l.alias) ? loras.map((l: any) => l.name).join('\n') : ''],
  ...more.filter(([k]) => !HEAD.includes(String(k)))]; };

/** A row only where there is something to say: a schedule with no CFG or denoise has none to show. */
const some = (label: string, v: number | null | undefined): KV => v == null ? [] : [[label, num(v)]];
export const samplingKv = (d: any): KV => d.passes?.length > 1 ? passesKv(d) : [['seed (Z)', num(d.seed)], ...some('steps (S)', d.steps), ...factsKv(d, 'sampling'), ...some('cfg', d.cfg),
  ...some('guidance', d.guidance), ...some('shift', d.shift),
  ['sampler', [d.sampler, d.scheduler].filter(Boolean).join(' · ') || '—'], ...some('denoise', d.denoise)];

/** A schedule split in passes (Wan 2.2's high and low noise): the seed and steps, then each pass on its own lines. */
const passesKv = (d: any): KV => [['seed (Z)', num(d.seed)], ['steps (S)', num(d.steps)],
  ...d.passes.map((p: any, i: number) => [`pass ${i + 1}`, [`steps ${num(p.start)}–${num(p.end)}${p.noise ? '' : ', no new noise'}`,
    `${p.sampler ?? '—'} · ${p.scheduler ?? '—'}`, `cfg ${num(p.cfg)}${p.shift != null ? ` · shift ${num(p.shift)}` : ''}`,
    ...(p.model ? [p.model] : []), ...(p.loras ?? []).map((l: any) => `${l.name} (${num(l.strength)})`)].join('\n')] as KeyValue),
  ...some('denoise', d.denoise)];

/** A video's own rows: its length as the file is (the one chosen, while there is no file), its frames and its shape. */
export const videoKv = (d: any): KV => {
  const secs = d.fps && d.frame_count ? d.frame_count / d.fps : null;
  return [...(secs ? [['length', `${secs.toFixed(1)} s · ${d.frame_count} frames · ${num(Math.round(d.fps * 100) / 100)} fps`] as KeyValue] : []), ...factsKv(d, 'video')];
};
