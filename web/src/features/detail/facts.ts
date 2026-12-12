// An image's or a job's model and sampling, as rows of the side panel.
import { num } from '../../lib/format';
import type { KeyValue } from '../../ui';

type KV = KeyValue[];
export const modelKv = (d: any): KV => [['family', d.family_label || '—'],
  ['model', d.model_alias || d.model || '—', d.model_alias ? d.model : ''],
  ['loras', (d.loras || []).map((l: any) => `${l.alias || l.name} (${num(l.strength)})`).join('\n') || '—',
    (d.loras || []).some((l: any) => l.alias) ? d.loras.map((l: any) => l.name).join('\n') : '']];
export const samplingKv = (d: any): KV => [['seed (Z)', num(d.seed)], ['steps (S)', num(d.steps)], ['cfg', num(d.cfg)],
  ...(d.guidance != null ? [['guidance', num(d.guidance)] as KeyValue] : []), ...(d.shift != null ? [['shift', num(d.shift)] as KeyValue] : []),
  ['sampler', `${d.sampler ?? '—'} · ${d.scheduler ?? '—'}`], ['denoise', num(d.denoise)]];
