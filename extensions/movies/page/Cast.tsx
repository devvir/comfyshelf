// The cast: everybody and everything the script calls by name, and what each name stands for.
import { OWN } from './movies';
import { useState } from 'react';
import { makeOwnPicture, Button, Clickable, Dialog, DialogBody, Dropdown, FormGrid, FormRow, Group, Hint, Icon, IconButton, pick, Suggest, TagsField, TextArea, TextField } from 'comfyshelf';
import { Cut, type Picture } from './Cut';
import { newMember, renamed, taken, WHAT } from './draft';
import type { Writing } from './movies';
import type { Member } from './types';
import s from './Movie.module.css';

export function Cast({ w, there }: { w: Writing; there: Set<string> /* who is in some scene */ }) {
  const { draft, change } = w, [open, setOpen] = useState<number | null>(null), cast = draft!.cast;
  const set = (i: number, x: Partial<Member>) => change(d => ({ ...d, cast: d.cast.map((m, k) => k === i ? { ...m, ...x } : m) }));
  const [cutting, setCutting] = useState<{ pictures: Picture[]; at?: number } | null>(null);
  const pictureOf = (c: { id: number; thumb: string; file: string }): Picture => ({ id: c.id, thumb: c.thumb, file: c.file });
  const picture = async (i: number) => {
    const m = cast[i];
    if (m.picture != null && m.file) return setCutting({ at: i, pictures: [{ id: m.picture, thumb: m.box ? null : m.thumb ?? null, file: m.file }] });
    const [c] = await pick({ title: `Choose a picture of ${m.name || 'them'}`, kind: 'images', own: OWN, many: false });
    if (c) setCutting({ at: i, pictures: [pictureOf(c)] });
  };
  const add = async () => {
    const cards = await pick({ title: 'Add to the cast', kind: 'images', own: OWN, many: true });
    if (cards.length) setCutting({ pictures: cards.map(pictureOf) });
  };
  const twice = (m: Member) => !!m.name.trim() && cast.filter(x => x.name.trim() === m.name.trim()).length > 1;
  const shown = open != null ? cast[open] : undefined;
  return <section className={s.part}>
    <header className={s.head}><h3>Cast</h3></header>
    {!cast.length && <Hint>People, places and things, by the names the story gives them.</Hint>}
    <ul className={s.cast}>{cast.map((m, i) => <li key={i} className={s.member} data-member={m.name}>
      <Clickable className={s.face} title={m.picture != null ? 'Cut out or change the picture' : 'Choose a picture'} aria-label={`Picture of ${m.name || 'somebody'}`} onClick={() => void picture(i)}>
        {m.thumb ? <img src={m.thumb} alt="" /> : <Icon name={m.picture != null ? 'warn' : 'plus'} size={18} />}</Clickable>
      <NameField value={m.name} bad={twice(m)} onCommit={v => change(d => { const was = d.cast[i].name; return { ...renamed(d, was, v), cast: d.cast.map((x, k) => k === i ? { ...x, name: v } : x) }; })} />
      <Suggest size="xs" className={s.what} data={WHAT} value={m.what} onChange={v => set(i, { what: v })} placeholder="woman" aria-label={`What ${m.name || 'it'} is`} />
      <IconButton icon="settings" label={`Look and voice of ${m.name || 'somebody'}`} size={26} iconSize={15} data-on={!!(m.look || m.voice || m.also.length) || undefined} onClick={() => setOpen(i)} />
      <IconButton icon="trash" label={`Remove ${m.name || 'somebody'}`} size={26} iconSize={15} onClick={() => change(d => ({ ...d, cast: d.cast.filter((_, k) => k !== i) }))} />
      {draft!.scenes.length > 0 && m.name.trim() && !there.has(m.name.trim()) && <small className={s.absent}>In no scene</small>}
    </li>)}</ul>
    <Group gap={6}><Button size="compact-sm" onClick={() => void add()}>Add from pictures...</Button>
      <Button size="compact-sm" title="A place, a person or a thing drawn from your words" onClick={() => makeOwnPicture(OWN)}>Create a picture...</Button>
      <Button size="compact-sm" onClick={() => change(d => ({ ...d, cast: [...d.cast, newMember()] }))}>Add without a picture</Button></Group>
    {cutting && <Cut pictures={cutting.pictures} member={cutting.at != null ? { at: cutting.at, ...cast[cutting.at] } : undefined} onClose={() => setCutting(null)}
      onDone={all => { change(d => taken(d, all)); setCutting(null); }} />}
    <Dialog opened={!!shown} onClose={() => setOpen(null)} title={shown?.name || 'Look and voice'} size={520}>
      {shown && <DialogBody><FormGrid>
        <FormRow label="Other names" tip="What else the story calls them, such as the waitress. Each means the same person."><TagsField value={shown.also} onChange={v => set(open!, { also: v })} aria-label="Other names" /></FormRow>
        <FormRow label="Look" tip="How they look, for somebody without a picture: a tall man in a grey suit. It is said in every scene they are in. With a picture, the picture is what counts.">
          <TextArea minRows={2} maxRows={6} value={shown.look} onChange={v => set(open!, { look: v })} placeholder="a tall man in a grey suit" aria-label="Look" /></FormRow>
        <FormRow label="Voice" tip="How they sound when they speak. It is said in every scene they speak in, so the voice changes less from one scene to the next.">
          <TextField value={shown.voice} onChange={v => set(open!, { voice: v })} placeholder="low, a little hoarse" aria-label="Voice" /></FormRow>
        {shown.picture != null && <FormRow label="Background" tip="What is behind somebody in their picture can turn up in the scene. Cut out: only they are taken from it. By default everybody is cut out, and a place stays whole.">
          <Dropdown auto="Cut out, but for a place" value={shown.cut} onChange={v => set(open!, { cut: v })} data={[{ value: 'yes', label: 'Cut out' }, { value: 'no', label: 'Keep the whole picture' }]} aria-label="Background" /></FormRow>}
      </FormGrid><Group justify="flex-end" mt="md"><Button tone="primary" onClick={() => setOpen(null)}>Done</Button></Group></DialogBody>}
    </Dialog>
  </section>;
}

/** A name, changed everywhere once it is whole: not at each letter. */
function NameField({ value, bad, onCommit }: { value: string; bad: boolean; onCommit: (v: string) => void }) {
  const [typed, setTyped] = useState<string | null>(null);
  const done = () => { if (typed !== null && typed.trim() !== value) onCommit(typed.trim()); setTyped(null); };
  return <TextField size="xs" className={s.called} value={typed ?? value} onChange={setTyped} onBlur={done} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur(); }}
    placeholder="Name" aria-label="Name" error={bad} title={bad ? 'Somebody else has this name' : undefined} />;
}
