// Pieces of the New task window that stand alone: the plan's line, the picture, the passes' settings, the button
// that opens a saved workflow.
import { useEffect, useRef, useState } from 'react';
import { useWorkflowFiles } from '../../api/queries';
import type { GenPlan, GenTemplate } from '../../api/types';
import { FormRow, IconButton, Segmented, SettingField, showMenuAt, Thumb } from '../../ui';
import { MemoryNote } from '../task/MemoryNote';
import { usePreviewUrl } from '../preview/LivePreview';
import { plural } from '../../lib/format';

export function PlanLine({ plan, error, checking, can, onUse }: { plan: GenPlan | null; error: string | null; checking: boolean; can?: (file: string, use: string) => boolean; onUse?: (use: Record<string, string>) => void }) {
  if (error) return <div className="bad" title={error}>{error}</div>;
  if (checking || !plan) return <div>{checking ? 'checking…' : ''}</div>;
  const parts = [`${plural(plan.send, 'new job')}`];
  if (plan.exist) parts.push(`${plan.exist} already exist${plan.exist === 1 ? 's' : ''}`);
  if (plan.trashed) parts.push(`${plan.trashed} in the trash`);
  if (plan.queued) parts.push(`${plan.queued} already queued`);
  if (plan.failed) parts.push(`${plan.failed} cannot be generated`);
  const more = plan.reasons?.length ? plan.reasons.join('; ') : plan.seeds.length ? `seeds ${plan.seeds.join(', ')}` : '';
  return <><div><b>{parts[0]}</b>{parts.slice(1).map(p => ` · ${p}`)}</div>{plan.memory ? <MemoryNote note={plan.memory} can={can} onUse={onUse} /> : <small title={more}>{more}</small>}</>;
}

export function ThumbOrPreview({ src }: { src: string | null }) {
  const preview = usePreviewUrl();
  return <Thumb src={src || preview} />;
}

/** A workflow of yours from ComfyUI's workflows folder (it must be for the model's family). */
export function OpenWorkflow({ onPick }: { onPick: (path: string) => void }) {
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

/** A schedule split in passes (Wan 2.2's high and low noise): the whole's settings (steps, where the second pass
 *  starts), then the passes' own, all at once (Both: the value they share, or Varies) or one pass at a time.
 *  shown: a setting's value as the form holds it; onChange: one value for these settings. */
export function PassSettings({ settings, passes, shown, onChange }: { settings: GenTemplate['settings']; passes: number;
  shown: (key: string) => any; onChange: (keys: string[], v: any) => void }) {
  const [scope, setScope] = useState('both');
  const whole = settings.filter(x => x.of_pass == null);
  const field = (x: GenTemplate['settings'][0], keys: string[]) => {
    const vals = keys.map(shown), mixed = vals[0] == null || vals.some(v => v !== vals[0]);
    return <SettingField key={x.key} x={x} batch={false} set value={vals[0]} mixed={mixed} onChange={v => onChange(keys, v)} />;
  };
  const own = scope === 'both'
    ? [...new Set(settings.filter(x => x.of_pass != null).map(x => x.key.split('@')[0]))].map(base => {
        const keys = settings.filter(x => x.of_pass != null && x.key.split('@')[0] === base);
        return field({ ...keys[0], key: base }, keys.map(x => x.key));
      })
    : settings.filter(x => x.of_pass === +scope).map(x => field(x, [x.key]));
  return <>
    {whole.map(x => field(x, [x.key]))}
    {settings.some(x => x.of_pass != null) && <FormRow label="Passes"><Segmented size="xs" aria-label="Passes" value={scope} onChange={setScope}
      data={[['both', 'Both'], ...Array.from({ length: passes }, (_, i) => [String(i + 1), `Pass ${i + 1}`] as [string, string])]} /></FormRow>}
    {own}
  </>;
}
