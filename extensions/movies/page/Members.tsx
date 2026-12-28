// One list of what a movie is made with: its cast, its places or its things (kinds.ts). Each is called by a name in the
// story, and may have a picture.
import { OWN } from './movies';
import { useState } from 'react';
import { makeOwnPicture, Button, Clickable, Dialog, DialogBody, Dropdown, FormGrid, FormRow, Group, Hint, Icon, IconButton, pick, showMenuAt, Suggest, TagsField, TextArea, TextField } from 'comfyshelf';
import { Cut, type Picture } from './Cut';
import { newMember, renamed, taken } from './draft';
import { KINDS, type Is } from './kinds';
import type { Writing } from './movies';
import type { Member } from './types';
import s from './Movie.module.css';

export function Members({ w, kind, there }: { w: Writing; kind: Is; there: Set<string> /* who and what is in some scene */ }) {
  const { draft, change } = w, [open, setOpen] = useState<number | null>(null), cast = draft!.cast, of = KINDS[kind];
  const set = (i: number, x: Partial<Member>) => change(d => ({ ...d, cast: d.cast.map((m, k) => k === i ? { ...m, ...x } : m) }));
  const [cutting, setCutting] = useState<{ pictures: Picture[]; at?: number } | null>(null);
  const pictureOf = (c: { id: number; thumb: string; file: string }): Picture => ({ id: c.id, thumb: c.thumb, file: c.file });
  const picture = async (i: number) => {
    const m = cast[i];
    if (m.picture != null && m.file) return setCutting({ at: i, pictures: [{ id: m.picture, thumb: m.box ? null : m.thumb ?? null, file: m.file }] });
    const [c] = await pick({ title: `Choose a picture of ${m.name || of.nobody}`, kind: 'images', own: OWN, many: false });
    if (c) setCutting({ at: i, pictures: [pictureOf(c)] });
  };
  const add = async () => {
    const cards = await pick({ title: of.add, kind: 'images', own: OWN, many: true });
    if (cards.length) setCutting({ pictures: cards.map(pictureOf) });
  };
  const twice = (m: Member) => !!m.name.trim() && cast.filter(x => x.name.trim() === m.name.trim()).length > 1;
  const shown = open != null ? cast[open] : undefined;
  return <section className={s.part}>
    <header className={s.head}><h3>{of.title}</h3><span className={s.space} />
      <Button size="compact-xs" aria-label={of.add} onClick={e => showMenuAt(e.currentTarget, [
        { label: 'From pictures...', run: () => void add() },
        { label: 'Create a picture...', title: 'Drawn from your words, and kept with the pictures of Movies', run: () => makeOwnPicture(OWN) },
        { label: 'Without a picture', run: () => change(d => ({ ...d, cast: [...d.cast, newMember({ kind })] })) }])}>Add...</Button></header>
    {!cast.some(m => m.kind === kind) && <Hint>{of.hint}</Hint>}
    <ul className={s.cast}>{cast.map((m, i) => m.kind !== kind ? null : <li key={i} className={s.member} data-member={m.name}>
      <Clickable className={s.face} title={m.picture != null ? 'Cut out or change the picture' : 'Choose a picture'} aria-label={`Picture of ${m.name || of.nobody}`} onClick={() => void picture(i)}>
        {m.thumb ? <img src={m.thumb} alt="" /> : <Icon name={m.picture != null ? 'warn' : 'plus'} size={18} />}</Clickable>
      <NameField value={m.name} bad={twice(m)} onCommit={v => change(d => { const was = d.cast[i].name; return { ...renamed(d, was, v), cast: d.cast.map((x, k) => k === i ? { ...x, name: v } : x) }; })} />
      <Suggest size="xs" className={s.what} data={of.what} value={m.what} onChange={v => set(i, { what: v })} placeholder={of.what[0]} aria-label={`What ${m.name || 'it'} is`} />
      <IconButton icon="settings" label={`${kind === 'person' ? 'Look and voice' : 'Look'} of ${m.name || of.nobody}`} size={26} iconSize={15} data-on={!!(m.look || m.voice || m.also.length) || undefined} onClick={() => setOpen(i)} />
      <IconButton icon="trash" label={`Remove ${m.name || of.nobody}`} size={26} iconSize={15} onClick={() => change(d => ({ ...d, cast: d.cast.filter((_, k) => k !== i) }))} />
      {draft!.scenes.length > 0 && m.name.trim() && !there.has(m.name.trim()) && <small className={s.absent}>In no scene</small>}
    </li>)}</ul>
    {cutting && <Cut kind={kind} pictures={cutting.pictures} member={cutting.at != null ? { at: cutting.at, ...cast[cutting.at] } : undefined} onClose={() => setCutting(null)}
      onDone={all => { change(d => taken(d, all, kind)); setCutting(null); }} />}
    <Dialog opened={!!shown} onClose={() => setOpen(null)} title={shown?.name || (kind === 'person' ? 'Look and voice' : 'Look')} size={520}>
      {shown && <DialogBody><FormGrid>
        <FormRow label="Other names" tip={kind === 'person' ? 'What else the story calls them, such as the waitress. Each means the same person.' : 'What else the story calls it. Each means the same one.'}><TagsField value={shown.also} onChange={v => set(open!, { also: v })} aria-label="Other names" /></FormRow>
        <FormRow label="Look" tip={kind === 'person' ? 'How they look, for somebody without a picture: a tall man in a grey suit. It is said in every scene they are in. With a picture, the picture is what counts.' : 'How it looks, without a picture. It is said in every scene it is in. With a picture, the picture is what counts.'}>
          <TextArea minRows={2} maxRows={6} value={shown.look} onChange={v => set(open!, { look: v })} placeholder={LOOKS[kind]} aria-label="Look" /></FormRow>
        {kind === 'person' && <FormRow label="Voice" tip="How they sound when they speak. It is said in every scene they speak in, so the voice changes less from one scene to the next.">
          <TextField value={shown.voice} onChange={v => set(open!, { voice: v })} placeholder="low, a little hoarse" aria-label="Voice" /></FormRow>}
        {shown.picture != null && <FormRow label="Background" tip="What is behind somebody in their picture can turn up in the scene. Cut out: only they are taken from the picture. The cast and things are cut out unless you say otherwise. A place keeps its whole picture.">
          <Dropdown auto={kind === 'place' ? 'Keep the whole picture' : 'Cut out'} value={shown.cut} onChange={v => set(open!, { cut: v })} data={[{ value: 'yes', label: 'Cut out' }, { value: 'no', label: 'Keep the whole picture' }]} aria-label="Background" /></FormRow>}
      </FormGrid><Group justify="flex-end" mt="md"><Button tone="primary" onClick={() => setOpen(null)}>Done</Button></Group></DialogBody>}
    </Dialog>
  </section>;
}

const LOOKS: Record<Is, string> = { person: 'a tall man in a grey suit', place: 'a narrow hallway with green tiles', thing: 'an old red bicycle' };

/** A name, changed everywhere once it is whole: not at each letter. */
function NameField({ value, bad, onCommit }: { value: string; bad: boolean; onCommit: (v: string) => void }) {
  const [typed, setTyped] = useState<string | null>(null);
  const done = () => { if (typed !== null && typed.trim() !== value) onCommit(typed.trim()); setTyped(null); };
  return <TextField size="xs" className={s.called} value={typed ?? value} onChange={setTyped} onBlur={done} onKeyDown={e => { if (e.key === 'Enter') e.currentTarget.blur(); }}
    placeholder="Name" aria-label="Name" error={bad} title={bad ? 'Somebody else has this name' : undefined} />;
}
