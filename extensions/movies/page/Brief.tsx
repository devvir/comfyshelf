// What the movie is to be, for whoever writes it: its type, its look, how long, and what its maker is after. The rest is
// in its settings.
import { useState } from 'react';
import { Button, Dropdown, FormGrid, FormRow, Hint, NumberField, TextArea } from 'comfyshelf';
import { useChoices, type Writing } from './movies';
import { CUSTOM, Preset } from './Preset';
import type { Brief as Said } from './types';
import s from './Movie.module.css';

const LENGTHS = [15, 30, 60, 120, 180, 300];
const long = (n: number) => n < 60 ? `${n} seconds` : n === 60 ? '1 minute' : `${n / 60} minutes`;

/** How long the movie is to be: as its story needs, about so long, or any length. */
function Length({ value, onChange }: { value: number | null; onChange: (v: number | null) => void }) {
  const [own, setOwn] = useState(false), custom = own || value != null && !LENGTHS.includes(value);
  return <div style={{ display: 'flex', gap: 6 }}>
    <Dropdown size="xs" style={{ flex: 1 }} auto="As the story needs" value={custom ? CUSTOM : value == null ? '' : String(value)} aria-label="Length" data={[{ value: CUSTOM, label: 'Custom' }, ...LENGTHS.map(n => ({ value: String(n), label: `About ${long(n)}` }))]}
      onChange={v => { setOwn(v === CUSTOM); if (v !== CUSTOM) onChange(v ? Number(v) : null); else onChange(value ?? 45); }} />
    {custom && <NumberField size="xs" kind="int" w={92} min={1} max={1800} suffix=" s" value={value ?? ''} onChange={v => typeof v === 'number' && v > 0 && onChange(v)} aria-label="Length in seconds" />}
  </div>;
}

export function Brief({ w, onMore }: { w: Writing; onMore: () => void }) {
  const { draft, change, movie } = w, b = draft!.brief, all = useChoices();
  const set = (x: Partial<Said>) => change(d => ({ ...d, brief: { ...d.brief, ...x } }));
  return <section className={s.part} data-brief>
    <header className={s.head}><h3>Movie</h3><span className={s.space} /><Button size="compact-xs" onClick={onMore}>More...</Button></header>
    <FormGrid>
      <FormRow label="Type" tip="What kind of movie it is. The language model that writes it knows what a comedy or a horror film asks for: how people talk, what is heard, how it is filmed. Custom: say it in your own words.">
        <Preset label="Type" none="Any" options={all?.kinds ?? []} value={b.kind} onChange={kind => set({ kind })} text={b.kind_text} onText={kind_text => set({ kind_text })} placeholder="A comedic sitcom in the style of the nineties" lines /></FormRow>
      <FormRow label="Look" tip="How the picture looks. It is said in every scene, so they match. Custom: say it in your own words.">
        <Preset label="Look" none="Not set" options={all?.styles ?? []} value={b.style} onChange={style => set({ style })} text={b.style_text} onText={style_text => set({ style_text })} placeholder="Oil painting, thick brush strokes" lines /></FormRow>
      <FormRow label="Length" tip="About how long the movie is to be. A story too short for it gets more moments, and a long one is told in fewer.">
        <Length value={b.seconds} onChange={seconds => set({ seconds })} /></FormRow>
    </FormGrid>
    <label className={s.look}><span>What you are after</span>
      <TextArea minRows={2} maxRows={8} value={b.tone} onChange={tone => set({ tone })} placeholder="Light and silly, until the last scene." aria-label="What you are after" /></label>
    <label className={s.look}><span>In every scene</span>
      <TextArea minRows={2} maxRows={8} value={draft!.look} onChange={v => change({ look: v })} placeholder="It is raining. Everybody wears winter coats." aria-label="In every scene" />
      {!!movie?.every && <Hint>Also in every scene: {movie.every}</Hint>}</label>
  </section>;
}
