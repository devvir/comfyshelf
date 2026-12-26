import type { Effect, EffectKind } from '../model';
import { useEditor } from '../state/context';
import { Button } from '../ui/Button';
import { ColorField } from '../ui/ColorField';
import { Select } from '../ui/Select';
import { Slider } from '../ui/Slider';
import { TextArea } from '../ui/TextArea';
import { Toggle } from '../ui/Toggle';

/** One effect on a clip: each of its settings, drawn from the kind's own description, with its tip. */
export function EffectForm({ clip, effect, kind, index, first, last }: { clip: string; effect: Effect; kind?: EffectKind; index: number; first: boolean; last: boolean }) {
  const e = useEditor();
  if (!kind) return null;
  const set = (name: string, value: number | boolean | string) =>
    e.actions.edit([{ edit: 'set_effect', clip, effect: effect.id, params: { [name]: value } }], `Change ${kind.label}`);
  return (
    <fieldset className="reel-effect">
      <legend data-tip={kind.tip}>{kind.label}</legend>
      <div className="reel-effect-tools">
        <Button icon="back" tip="Apply earlier" disabled={first} label={`Move ${kind.label} up`}
          onClick={() => e.actions.edit([{ edit: 'move_effect', clip, effect: effect.id, to: index - 1 }])} />
        <Button icon="forward" tip="Apply later" disabled={last} label={`Move ${kind.label} down`}
          onClick={() => e.actions.edit([{ edit: 'move_effect', clip, effect: effect.id, to: index + 1 }])} />
        <Button icon="trash" tip={`Remove ${kind.label}`} onClick={() => e.actions.edit([{ edit: 'remove_effect', clip, effect: effect.id }])} />
      </div>
      {kind.params.map((p) => {
        if (p.when && !(effect.params[p.when] ?? kind.params.find((q) => q.name === p.when)?.default)) return null;  // its switch is off
        const v = effect.params[p.name] ?? p.default;
        if (p.type === 'number') {
          return <Slider key={p.name} label={p.label} tip={p.tip} value={Number(v)} min={p.min ?? 0} max={p.max ?? 1} step={p.step ?? 0.01} onChange={(x) => set(p.name, x)} />;
        }
        if (p.type === 'text') return <TextArea key={p.name} label={p.label} tip={p.tip} value={String(v)} onChange={(x) => set(p.name, x)} />;
        if (p.type === 'color') return <ColorField key={p.name} label={p.label} tip={p.tip} value={String(v)} onChange={(x) => set(p.name, x)} />;
        if (p.type === 'bool') return <Toggle key={p.name} label={p.label} tip={p.tip} value={!!v} onChange={(x) => set(p.name, x)} />;
        if (p.type === 'choice') {
          return <Select key={p.name} label={p.label} tip={p.tip} value={String(v)} options={p.choices.map((c) => ({ value: c, label: c }))} onChange={(x) => set(p.name, x)} />;
        }
        return (
          <div key={p.name} className="reel-field" data-tip={p.tip}>
            <span>{p.label}</span>
            <Button tip={`Choose the ${p.label.toLowerCase()}`} onClick={async () => {
              const [media] = (await e.host.pickMedia?.((p.accepts || 'any') as 'look' | 'any', false)) ?? [];
              if (media) set(p.name, media);
            }}>{v ? (e.host.mediaName?.(String(v)) ?? String(v).split('/').pop()) : 'Choose…'}</Button>
          </div>
        );
      })}
    </fieldset>
  );
}
