// What made two images different: the settings that differ between them (the rest is the same).
import type { Card } from '../../api/types';
import { shortName } from '../../lib/format';

const model = (c: Card) => c.model_alias || (c.model ? shortName(c.model) : '');
const loras = (c: Card) => c.loras.map(l => `${l.alias || shortName(l.name)}${l.strength != null && l.strength !== 1 ? ` ×${l.strength}` : ''}`).join(', ') || 'none';
const FIELDS: [string, (c: Card) => unknown][] = [
  ['prompt', c => c.prompt_alias || c.prompt_hash?.slice(0, 8)], ['model', model], ['LoRAs', loras], ['seed', c => c.seed], ['steps', c => c.steps],
  ['CFG', c => c.cfg], ['sampler', c => c.sampler], ['scheduler', c => c.scheduler], ['size', c => c.width && c.height ? `${c.width}×${c.height}` : ''],
];

/** [what, A's, B's] for each setting that differs. */
export function differences(a: Card, b: Card): [string, string, string][] {
  return FIELDS.map(([k, f]) => [k, String(f(a) ?? ''), String(f(b) ?? '')] as [string, string, string]).filter(([, x, y]) => x !== y);
}
