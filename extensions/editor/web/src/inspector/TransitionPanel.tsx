import { findTransition } from '../model';
import { useEditor, useEditorState } from '../state/context';
import { rateOf } from '../state/selectors';
import { Button } from '../ui/Button';
import { NumberField } from '../ui/NumberField';
import { Select } from '../ui/Select';

export function TransitionPanel({ id }: { id: string }) {
  const e = useEditor();
  const t = useEditorState((s) => (s.shown ? findTransition(s.shown, id)?.transition ?? null : null));
  const kinds = useEditorState((s) => s.caps?.transitions ?? []);
  const rate = useEditorState((s) => rateOf(s.shown));
  if (!t) return null;
  return (
    <div className="reel-panel">
      <h3>Transition</h3>
      <Select label="Kind" tip={kinds.find((k) => k.name === t.kind)?.tip} value={t.kind} options={kinds.map((k) => ({ value: k.name, label: k.label }))}
        onChange={(kind) => e.actions.edit([{ edit: 'set_transition', transition: t.id, kind }])} />
      <NumberField label="Length" tip="How long the two clips overlap. A longer one pulls the clips after it back." value={Number((t.length / rate).toFixed(2))}
        min={1 / rate} max={60} step={0.1} suffix="s"
        onChange={(sec) => e.actions.edit([{ edit: 'set_transition', transition: t.id, length: Math.max(1, Math.round(sec * rate)) }])} />
      <Button icon="trash" tone="danger" tip="Remove the transition" onClick={() => {
        e.actions.edit([{ edit: 'remove_transition', transition: t.id }]);
        e.store.set({ selection: { clips: [], transition: null } });
      }}>Remove</Button>
    </div>
  );
}
