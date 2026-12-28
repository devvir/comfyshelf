// Every text of a part of the app, to read and change: the list of them, and the one chosen with its fields, what goes in
// its holes and ComfyShelf's own to compare with. A change is saved as it is typed, for the whole space, or for one thing
// only (own: a movie).
import { useEffect, useRef, useState } from 'react';
import { errorText } from '../../api/client';
import { matches } from '../../lib/match';
import { usePhone } from '../../ui/phone';
import { askText, ask, Button, Collapsible, Dropdown, FormRow, Hint, IconButton, Segmented, showMenuAt, SectionTitle, Tag, TextArea, TextBlock, TextField, toastError, Toggle } from '../../ui';
import { addText, dropText, keyOf, saveText, useTexts, type Over, type TextEntry, type TextSet, type Values } from './texts';
import s from './Texts.module.css';

/** Changes for one thing only, on top of the space's. label, all: what the two are called ("This movie", "Every movie").
 *  The window opens on the one thing's own. says: a sentence for each, on what a change there reaches. */
export interface OwnTexts { label: string; all: string; values: Over; onChange: (v: Over) => void; says?: { own: string; all: string } }

interface Props { of?: string; sets?: string[] /* only these */; own?: OwnTexts; search?: string; at?: string /* the one open first: "set/entry" */; tools?: React.ReactNode;
  /** A sentence under the bar on what a change here reaches, where that is not plain (with own: own.says). */
  note?: string }

export function TextsEditor({ of = '', sets, own, search, at, tools, note }: Props) {
  const { data, error } = useTexts(of), phone = usePhone(), [open, setOpen] = useState(at ?? ''), [typed, setTyped] = useState(''), [mine, setMine] = useState(!!own);
  if (error) return <Hint tone="error">{errorText(error)}</Hint>;
  if (!data) return <Hint>Loading…</Hint>;
  const q = search ?? typed, all = sets ? sets.flatMap(id => data.find(x => x.id === id) ?? []) : data;
  const found = all.map(x => ({ ...x, entries: x.entries.filter(e => matches(q, x.label, e.label, e.group, ...Object.values(e.values))) })).filter(x => x.entries.length || x.grows && !q);
  const every = found.flatMap(x => x.entries.map(e => ({ set: x, entry: e, key: keyOf(x.id, e.id) }))), now = every.find(x => x.key === open) ?? every[0];
  const changed = (x: { entry: TextEntry; key: string }) => own && mine ? !!own.values[x.key] : x.entry.changed;
  const add = async (set: TextSet, from?: TextEntry) => {
    const label = await askText({ title: `New ${set.grows}`, action: 'Add', input: { label: 'Name', value: from ? `${from.label} (copy)` : '' } });
    if (!label) return;
    try { setOpen(keyOf(set.id, await addText(set.id, label, from?.values ?? {}))); setTyped(''); } catch (e) { toastError(e); }
  };
  const parts = [...new Set(found.map(x => x.group))], grow = own && mine ? [] : found.filter(x => x.grows);
  const says = own?.says ? own.says[mine ? 'own' : 'all'] : note;
  const groups = (x: TextSet) => [...new Set(x.entries.map(e => e.group))];
  return <div className={s.root} data-texts>
    <div className={s.bar}>
      {own && <Segmented size="xs" data={[['own', own.label], ['all', own.all]]} value={mine ? 'own' : 'all'} onChange={v => setMine(v === 'own')} aria-label="Changes are for" />}
      {search === undefined && <TextField size="xs" className={s.search} type="search" value={typed} onChange={setTyped} placeholder="Search the texts" aria-label="Search the texts" />}
      {tools}
    </div>
    {says && <p className={s.reach} data-reach>{says}</p>}
    <div className={s.split}>
      {phone ? <div className={s.pick}><Dropdown value={now?.key ?? null} onChange={setOpen} searchable aria-label="Text" style={{ flex: 1 }}
          data={found.flatMap(x => [{ group: x.label, items: x.entries.map(e => ({ value: keyOf(x.id, e.id), label: e.label })) }])} />
          {grow.length > 0 && <IconButton icon="plus" label="Add" size={36} onClick={e => showMenuAt(e.currentTarget, grow.map(x => ({ label: `New ${x.grows}...`, run: () => void add(x) })))} />}</div>
        : <nav className={s.list} aria-label="Texts">{parts.map(p => <div key={p}>{parts.length > 1 && <h3 className={s.part}>{p}</h3>}{found.filter(x => x.group === p).map(x => <section key={x.id} data-set={x.id}>
          <SectionTitle as="h4" extra={x.grows && !(own && mine) ? <Button size="compact-xs" title={`New ${x.grows}`} onClick={() => void add(x)}>Add</Button> : undefined}>{x.label}</SectionTitle>
          {groups(x).map(g => <div key={g}>{g && <div className={s.group}>{g}</div>}
            {x.entries.filter(e => e.group === g).map(e => { const key = keyOf(x.id, e.id); return <button key={e.id} type="button" className={s.item} data-off={e.off || undefined} aria-current={now?.key === key ? 'true' : undefined} onClick={() => setOpen(key)}>
              <span>{e.label}</span>{changed({ entry: e, key }) && <i className={s.dot} title="Changed" />}</button>; })}</div>)}
        </section>)}</div>)}</nav>}
      {now ? <One key={`${now.key}/${mine}`} set={now.set} entry={now.entry} own={mine ? own : undefined} onCopy={now.set.grows && !(own && mine) ? () => void add(now.set, now.entry) : undefined} />
        : <Hint>{q ? 'No text has these words.' : 'There is nothing here.'}</Hint>}
    </div>
  </div>;
}

const WAIT = 600;  // after the last key
/** One text. own: what is changed is that thing's only, and Reset goes back to the space's. */
function One({ set, entry, own, onCopy }: { set: TextSet; entry: TextEntry; own?: OwnTexts; onCopy?: () => void }) {
  const key = keyOf(set.id, entry.id), over = own?.values[key], base = own ? entry.values : entry.first, given = { ...entry.values, ...over };
  const [edits, setEdits] = useState<Values>({}), [label, setLabel] = useState<string | null>(null), [status, setStatus] = useState<{ ok?: boolean; error?: string }>({}), [first, setFirst] = useState(false);
  const waiting = useRef<{ values: Values; label: string | null } | null>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined), wrote = useRef(own);
  wrote.current = own;
  const save = useRef(async () => {});
  save.current = async () => {
    clearTimeout(timer.current);
    const todo = waiting.current, o = wrote.current;
    waiting.current = null;
    if (!todo) return;
    if (o) {
      const next = { ...o.values[key], ...todo.values }, left = Object.fromEntries(Object.entries(next).filter(([k, v]) => v.trim() !== (entry.values[k] ?? '').trim())), { [key]: _, ...others } = o.values;
      o.onChange(Object.keys(left).length ? { ...others, [key]: left } : others);
      return;
    }
    try { await saveText(set.id, entry.id, { values: todo.values, ...(todo.label != null && { label: todo.label }) }); setStatus({ ok: true }); setTimeout(() => setStatus(x => x.ok ? {} : x), 1200); }
    catch (e) { setStatus({ error: errorText(e) }); }
  };
  useEffect(() => () => { void save.current(); }, []);  // left before the last change was saved
  const later = (values: Values, name: string | null) => { waiting.current = { values: { ...waiting.current?.values, ...values }, label: name ?? waiting.current?.label ?? null }; clearTimeout(timer.current); timer.current = setTimeout(() => void save.current(), WAIT); };
  const type = (f: string, v: string) => { setEdits(x => ({ ...x, [f]: v })); later({ [f]: v }, null); };
  const shown = (f: string) => edits[f] ?? given[f] ?? '';
  const differs = !!base && set.fields.some(f => shown(f.id).trim() !== (base[f.id] ?? '').trim()), isOff = entry.off;
  const reset = async () => {
    clearTimeout(timer.current); waiting.current = null;
    setEdits({}); setStatus({});
    if (own) { const { [key]: _, ...others } = own.values; own.onChange(others); return; }
    try { await dropText(set.id, entry.id); } catch (e) { toastError(e); }
  };
  const remove = async () => {
    if (!await ask({ title: `Delete ${entry.label}?`, message: `This ${set.grows} will be deleted. Whatever uses it goes on without it.`, action: 'Delete', danger: true })) return;
    clearTimeout(timer.current); waiting.current = null;
    try { await dropText(set.id, entry.id); } catch (e) { toastError(e); }
  };
  return <article className={s.one} data-text={key}>
    <header className={s.head}><h3>{entry.label}</h3>{differs && !entry.own && <Tag tone="info">Changed</Tag>}
      <span className={s.space} />
      {set.switches && !own && <Toggle checked={!isOff} label={`Use ${entry.label}`} onChange={v => saveText(set.id, entry.id, { off: !v }).catch(toastError)} />}
      {onCopy && <Button size="compact-xs" title={`A new ${set.grows} from this one`} onClick={onCopy}>Copy</Button>}
      {entry.own && !own ? <Button size="compact-xs" tone="danger" onClick={() => void remove()}>Delete</Button>
        : <Button size="compact-xs" disabled={!differs && !(own && over)} title={own ? `As in ${own.all.toLowerCase()}` : 'As ComfyShelf has it'} onClick={() => void reset()}>Reset</Button>}
    </header>
    {(entry.tip || set.tip) && <Hint>{entry.tip || set.tip}</Hint>}
    <div className={s.fields}>
      {entry.own && !own && <FormRow label="Name"><TextField size="sm" value={label ?? entry.label} onChange={v => { setLabel(v); later({}, v); }} aria-label="Name" /></FormRow>}
      {set.fields.map(f => <FormRow key={f.id} label={f.label} tip={f.tip}>
        {f.lines ? <TextArea minRows={set.fields.length > 1 ? 3 : 8} maxRows={26} value={shown(f.id)} onChange={v => type(f.id, v)} onBlur={() => void save.current()} aria-label={f.label} />
          : <TextField size="sm" value={shown(f.id)} onChange={v => type(f.id, v)} onBlur={() => void save.current()} aria-label={f.label} />}</FormRow>)}
    </div>
    <div className={s.says}><Hint tone={status.error ? 'error' : status.ok ? 'ok' : undefined}>{status.error ?? (status.ok ? 'Saved' : '')}</Hint></div>
    {entry.holes.length > 0 && <dl className={s.holes}>{entry.holes.map(h => <div key={h.name}><dt>{`{${h.name}}`}</dt><dd>{h.is}</dd></div>)}</dl>}
    {!!set.always && <div className={s.always}><SectionTitle as="h4">Always added</SectionTitle><TextBlock>{set.always}</TextBlock>{set.why && <Hint mt={4}>{set.why}</Hint>}</div>}
    {differs && base && <Collapsible title={own ? own.all : "ComfyShelf's own"} open={first} onToggle={() => setFirst(!first)}>
      {set.fields.filter(f => shown(f.id).trim() !== (base[f.id] ?? '').trim()).map(f => <div key={f.id}>{set.fields.length > 1 && <Hint>{f.label}</Hint>}<TextBlock maxHeight={420}>{base[f.id] || 'Nothing'}</TextBlock></div>)}
    </Collapsible>}
  </article>;
}
