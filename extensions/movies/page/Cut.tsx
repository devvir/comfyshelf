// Who is in a picture: each person, place or thing taken from it gets a row (a name, what it is) and, when it is only a
// part of the picture, a box around it. With no box, it is the whole picture. Opened for the pictures just chosen, one
// after another, or for somebody of the cast; more people can be taken from the same picture either way.
import { OWN } from './movies';
import { useState } from 'react';
import { BoxPicker, Button, Dialog, DialogBody, Group, Hint, IconButton, pick, Suggest, TextField, type Box } from 'comfyshelf';
import { KINDS, type Is } from './kinds';
import s from './Movie.module.css';

export interface Picture { id: number; thumb: string | null; file: string }
/** at: who of the cast this is; none: somebody new. */
export interface Taken { at: number | null; name: string; what: string; box: Box | null; picture: Picture }

let made = 0;
type Row = Omit<Taken, 'picture'> & { key: string };
const row = (x: Partial<Row> = {}): Row => ({ key: `r${++made}`, at: null, name: '', what: '', box: null, ...x });

export function Cut({ pictures, member, kind, onDone, onClose }: { pictures: Picture[]; kind: Is; member?: { at: number; name: string; what: string; box: Box | null }; onDone: (taken: Taken[]) => void; onClose: () => void }) {
  const [all, setAll] = useState(() => pictures.map((picture, i) => ({ picture, rows: [row(i === 0 && member ? member : {})] })));
  const [k, setK] = useState(0), [active, setActive] = useState<string | null>(null);
  const { picture, rows } = all[k], last = k === all.length - 1, of = KINDS[kind], named = (r: Row, i: number) => r.name.trim() || `${of.one} ${i + 1}`;
  const setRows = (f: (rows: Row[]) => Row[]) => setAll(was => was.map((x, i) => i === k ? { ...x, rows: f(x.rows) } : x));
  const set = (key: string, x: Partial<Row>) => setRows(was => was.map(r => r.key === key ? { ...r, ...x } : r));
  const draw = (box: Box) => {  // around the first who has none yet, or somebody more
    const free = rows.find(r => !r.box);
    if (free) { set(free.key, { box }); setActive(free.key); } else { const more = row({ box }); setRows(was => [...was, more]); setActive(more.key); }
  };
  const other = async () => {
    const [c] = await pick({ title: 'Choose another picture', kind: 'images', own: OWN, many: false });
    if (c) setAll(was => was.map((x, i) => i === k ? { picture: { id: c.id, thumb: c.thumb, file: c.file }, rows: x.rows.map(r => ({ ...r, box: null })) } : x));
  };
  return <Dialog opened onClose={onClose} size={980} title={member?.name ? `Picture of ${member.name}` : of.asked} subtitle={all.length > 1 ? `${k + 1} of ${all.length}` : undefined}>
    <DialogBody>
      <div className={s.cut}>
        <div className={s.cutPicture}>
          <BoxPicker src={picture.file} alt="The picture" active={active} onActive={setActive} onChange={(key, box) => set(key, { box })} onDraw={draw} onRemove={key => set(key, { box: null })}
            boxes={rows.flatMap((r, i) => r.box ? [{ key: r.key, box: r.box, label: named(r, i) }] : [])} />
          <Hint>Drag around one person to use only that part.</Hint>
        </div>
        <div className={s.cutRows}>
          {rows.map((r, i) => <div key={r.key} className={s.cutRow} data-taken data-active={r.key === active || undefined} onFocus={() => setActive(r.key)}>
            <TextField size="xs" value={r.name} onChange={v => set(r.key, { name: v })} placeholder={named(r, i)} aria-label={`Name ${i + 1}`} data-autofocus={!i && !member || undefined} />
            <Suggest size="xs" data={of.what} value={r.what} onChange={v => set(r.key, { what: v })} placeholder={of.what[0]} aria-label={`What ${named(r, i)} is`} />
            <IconButton icon="trash" label={`Leave out ${named(r, i)}`} size={26} iconSize={15} disabled={rows.length < 2 || r.at != null} onClick={() => setRows(was => was.filter(x => x.key !== r.key))} />
            <small className="muted">{r.box ? 'Part of the picture' : 'Whole picture'}</small>
          </div>)}
          <Button size="compact-sm" onClick={() => setRows(was => [...was, row()])}>Add somebody</Button>
        </div>
      </div>
      <Group justify="space-between" mt="md">
        <Button onClick={() => void other()}>Choose another picture...</Button>
        <Group gap="xs">{k > 0 && <Button onClick={() => setK(k - 1)}>Back</Button>}
          {last ? <Button tone="primary" onClick={() => onDone(all.flatMap(x => x.rows.map(r => ({ at: r.at, name: r.name.trim(), what: r.what.trim(), box: r.box, picture: x.picture }))))}>{member ? 'Done' : of.add}</Button>
            : <Button tone="primary" onClick={() => setK(k + 1)}>Next</Button>}</Group>
      </Group>
    </DialogBody>
  </Dialog>;
}
