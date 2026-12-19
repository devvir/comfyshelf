// Pieces of the New task window that stand alone: the plan's line, the picture, a setting's field, the button
// that opens a saved workflow.
import { useEffect, useRef, useState } from 'react';
import { useWorkflowFiles } from '../../api/queries';
import type { GenPlan, GenTemplate } from '../../api/types';
import { VARIES, VARIES_TIP } from '../attributes/Create';
import { Dropdown, FormRow, IconButton, NumberField, Segmented, showMenuAt, Thumb } from '../../ui';
import { usePreviewUrl } from '../preview/LivePreview';

export function PlanLine({ plan, error, checking }: { plan: GenPlan | null; error: string | null; checking: boolean }) {
  if (error) return <div className="bad" title={error}>{error}</div>;
  if (checking || !plan) return <div>{checking ? 'checking…' : ''}</div>;
  const parts = [`${plan.send} new job${plan.send === 1 ? '' : 's'}`];
  if (plan.exist) parts.push(`${plan.exist} already exist${plan.exist === 1 ? 's' : ''}`);
  if (plan.trashed) parts.push(`${plan.trashed} in the trash`);
  if (plan.queued) parts.push(`${plan.queued} already queued`);
  if (plan.failed) parts.push(`${plan.failed} cannot be generated`);
  const more = plan.reasons?.length ? plan.reasons.join('; ') : plan.seeds.length ? `seeds ${plan.seeds.join(', ')}` : '';
  return <><div><b>{parts[0]}</b>{parts.slice(1).map(p => ` · ${p}`)}</div><small title={more}>{more}</small></>;
}

export function ThumbOrPreview({ src }: { src: string | null }) {
  const preview = usePreviewUrl();
  return <Thumb src={src || preview} />;
}

/** A setting. A batch: what all have (all), or Varies; a change sets it for all. */
export function SettingField({ x, value, batch, set, all, mixed, onChange }: { x: GenTemplate['settings'][0]; value: any; batch: boolean; set: boolean; all?: any;
  mixed?: boolean; onChange: (v: any) => void }) {  // mixed: the places it is written to hold different values
  const varies = mixed || (batch && !set && all == null), shown = varies ? null : batch && !set ? all : value;
  return <FormRow label={x.label}><div title={varies ? VARIES_TIP : undefined}>
    {x.type === 'select'
      ? <Dropdown searchable value={shown ?? null} placeholder={varies ? VARIES : undefined} data={x.options || []} onChange={onChange} aria-label={x.label} />
      : <NumberField kind={x.type === 'int' ? 'int' : 'float'} value={shown ?? ''} placeholder={varies ? VARIES : undefined} min={0} aria-label={x.label}
          onChange={v => onChange(v === '' ? '' : Number(v))} />}
  </div></FormRow>;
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
    <FormRow label="Passes"><Segmented size="xs" aria-label="Passes" value={scope} onChange={setScope}
      data={[['both', 'Both'], ...Array.from({ length: passes }, (_, i) => [String(i + 1), `Pass ${i + 1}`] as [string, string])]} /></FormRow>
    {own}
  </>;
}
