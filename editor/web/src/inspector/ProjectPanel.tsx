import { useEditor, useEditorState } from '../state/context';
import { NumberField } from '../ui/NumberField';
import { Select } from '../ui/Select';

const RATES = ['24000/1001', '24/1', '25/1', '30000/1001', '30/1', '50/1', '60000/1001', '60/1'];

function rateLabel(r: string): string {
  const [n, d] = r.split('/');
  return `${Number((Number(n) / Number(d)).toFixed(3))} fps`;
}

export function ProjectPanel() {
  const e = useEditor();
  const p = useEditorState((s) => s.shown!);
  const rates = RATES.includes(p.rate) ? RATES : [p.rate, ...RATES];
  return (
    <div className="reel-panel">
      <h3>Project</h3>
      <NumberField label="Width" tip="The picture's width in pixels. Sources of another shape are fitted inside it." value={p.width} min={16} max={7680} step={2}
        suffix="px" onChange={(width) => e.actions.edit([{ edit: 'set_format', width: Math.round(width / 2) * 2 }])} />
      <NumberField label="Height" tip="The picture's height in pixels." value={p.height} min={16} max={4320} step={2}
        suffix="px" onChange={(height) => e.actions.edit([{ edit: 'set_format', height: Math.round(height / 2) * 2 }])} />
      <Select label="Frame rate" tip="Frames per second of the timeline and the export. A change keeps every clip's time." value={p.rate}
        options={rates.map((r) => ({ value: r, label: rateLabel(r) }))} onChange={(rate) => e.actions.edit([{ edit: 'set_format', rate }])} />
      <p className="reel-dim">Select a clip to change its speed, colour or sound.</p>
    </div>
  );
}
