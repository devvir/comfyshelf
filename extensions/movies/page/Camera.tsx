// How a shot is filmed, for somebody who never held a camera: how close, from where, how the camera moves, how the shot
// begins, and what is heard. Nothing chosen: the video model's choice.
import { FormGrid, FormRow, PopoverButton, TextField } from 'comfyshelf';
import { useChoices } from './movies';
import { CUSTOM, Preset } from './Preset';
import type { Filmed, Shot } from './types';

const ROWS: { of: Filmed; label: string; tip: string; placeholder: string }[] = [
  { of: 'size', label: 'Seen', tip: 'How much of the people and the place is in the frame.', placeholder: 'only her hands' },
  { of: 'angle', label: 'From', tip: 'Where the camera stands.', placeholder: 'from inside the fridge' },
  { of: 'move', label: 'Camera', tip: 'How the camera moves during the shot.', placeholder: 'the camera falls to the floor' },
  { of: 'into', label: 'Begins with', tip: 'How the shot before turns into this one.', placeholder: 'the screen shatters to show' },
];

export function Camera({ shot, first, name, set }: { shot: Shot; first: boolean /* of its scene: nothing before it to cut from */; name: string; set: (v: Partial<Shot>) => void }) {
  const all = useChoices()?.camera;
  const known = (of: Filmed) => !shot[of] || !!all?.[of].some(t => t.id === shot[of]);
  const says = [...ROWS.filter(r => !(first && r.of === 'into')).flatMap(r => shot[r.of] && shot[r.of] !== 'cut' ? [all?.[r.of].find(t => t.id === shot[r.of])?.label ?? shot[r.of]!.trim()] : []), ...(shot.sound ? ['Sound'] : [])].filter(Boolean).join(' · ');
  return <PopoverButton size="compact-xs" width={340} label={says || 'Camera...'} title="How it is filmed" aria-label={`Camera of ${name}`} data-camera={says || undefined}>
    <FormGrid>
      {ROWS.filter(r => !(first && r.of === 'into')).map(r => <FormRow key={r.of} label={r.label} tip={r.tip}>
        <Preset inside label={r.label} none={r.of === 'into' ? 'Cut' : "The model's choice"} options={(all?.[r.of] ?? []).filter(t => t.id !== 'cut')} value={known(r.of) ? shot[r.of] === 'cut' ? '' : shot[r.of] ?? '' : CUSTOM}
          onChange={v => set({ [r.of]: v === CUSTOM ? ' ' : v })} text={known(r.of) ? '' : shot[r.of]!.trimStart()} onText={v => set({ [r.of]: v || ' ' })} placeholder={r.placeholder} /></FormRow>)}
      <FormRow label="Sound" tip="What is heard besides the voices: steps, rain, a door. Only for a video model that makes sound.">
        <TextField size="xs" value={shot.sound ?? ''} onChange={sound => set({ sound })} placeholder="cups, rain on the window" aria-label="Sound" /></FormRow>
    </FormGrid>
  </PopoverButton>;
}
