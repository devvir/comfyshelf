// The Shortcuts window (the menu, Shortcuts): every command there is, by area, with its keys. Keys are added by pressing
// them; ones another command of the area has are moved over after asking. Only what differs from the keys a command
// comes with is kept (the setting shortcuts.window.keys), so a new default reaches whoever has not changed that one.
import { useMemo, useState } from 'react';
import { hopeful } from '../../api/hopeful';
import { client, ok } from '../../api/client';
import { prefSet } from '../../api/prefs';
import { refresh } from '../../api/queries';
import { KEYS_SETTING, toLines } from '../../app/commands';
import { AREAS, browserDoes, browsersOwn, commands, readable, useChosenKeys, type Area, type Chosen, type Command } from '../../lib/shortcuts';
import { matches } from '../../lib/match';
import { useSession } from '../../store/session';
import { ask, Button, Dialog, FormRow, FormSection, IconButton, KeysField, SidebarLayout, Text, TextField, toast, toastError, usePhone, type IconName } from '../../ui';
import s from './ShortcutsWindow.module.css';

const ICONS: Record<Area, IconName> = { everywhere: 'home', gallery: 'gallery', panel: 'details', queue: 'queue', canvas: 'canvas', preview: 'play', window: 'enhance' };
const same = (a: string[], b: string[]) => a.length === b.length && a.every((x, i) => x === b[i]);

async function keep(chosen: Chosen) {
  const value = chosen.size ? toLines(chosen) : null;
  try { await hopeful(prefSet(KEYS_SETTING, value ?? []), () => ok(client.PUT('/api/prefs', { body: { key: KEYS_SETTING, value } }))); }
  catch (e) { toastError(e); refresh.prefs(); }
}

function List({ area, all, q }: { area: Area; all: Command[]; q: string }) {
  const chosen = useChosenKeys();
  const keysOf = (c: Command) => chosen.get(c.id) ?? c.keys ?? [];
  const set = (changes: [Command, string[]][]) => {
    const next = new Map(chosen);
    for (const [c, keys] of changes) if (same(keys, c.keys ?? [])) next.delete(c.id); else next.set(c.id, keys);
    void keep(next);
  };
  /** A command given these keys. Ones another command of its area has are asked about, and taken from it. */
  const give = async (c: Command, keys: string[]) => {
    const fresh = keys.filter(k => !keysOf(c).includes(k));
    const had = all.filter(x => x.area === c.area && x.id !== c.id && keysOf(x).some(k => fresh.includes(k)));
    if (had.length) {
      const which = fresh.filter(k => had.some(x => keysOf(x).includes(k))).map(readable).join(' and '), names = had.map(x => `“${x.label}”`).join(' and ');
      if (!await ask({ title: `Use ${which} for “${c.label}”?`, message: `${which} is now used for ${names}, which will no longer have it.`, action: 'Use here' })) return;
    }
    set([[c, keys], ...had.map((x): [Command, string[]] => [x, keysOf(x).filter(k => !fresh.includes(k))])]);
  };
  const add = async (c: Command, combo: string) => {
    const k = readable(combo), does = browserDoes(combo);
    if (keysOf(c).includes(combo)) { toast(`“${c.label}” already has ${k}.`); return; }
    if (browsersOwn(combo)) { toast(`The browser keeps ${k} for itself, so it would never reach ComfyShelf. Choose other keys, or install ComfyShelf as an app.`); return; }
    // (one that ComfyShelf uses already in this area, such as Ctrl+C: the question about that is the one to ask)
    if (does && !all.some(x => x.area === c.area && keysOf(x).includes(combo)) && !await ask({ title: `Use ${k} for “${c.label}”?`, message: `In a browser, ${k} ${does}. In ComfyShelf, it would do this instead wherever “${c.label}” works.`, action: 'Use here' })) return;
    await give(c, [...keysOf(c), combo]);
  };
  const lost = () => toast('The keys did not reach ComfyShelf. The browser or your system uses them. Choose other keys.');
  // what else these keys do: in this area (a new default met keys of the user's), and in the areas they share them with
  const elsewhere = (c: Command) => (combo: string) => {
    const others = AREAS.filter(a => a.id !== 'window' && (c.area === 'everywhere' || a.id === c.area || a.id === 'everywhere'));
    return others.flatMap(a => all.filter(x => x.area === a.id && x.id !== c.id && keysOf(x).includes(combo)).slice(0, 1).map(x => `${a.label}: ${x.label}`)).join('\n') || undefined;
  };
  // a search looks in every area, and says where each is
  const mine = all.filter(c => q ? matches(q, c.label, c.group ?? '', ...keysOf(c).map(readable)) : c.area === area);
  const heading = (c: Command) => [q && AREAS.find(a => a.id === c.area)!.label, c.group].filter(Boolean).join(' · ');
  if (!mine.length) return <Text c="dimmed">No shortcut matches the search.</Text>;
  return <>{[...new Set(mine.map(heading))].map(g => <FormSection key={g} title={g} labelWidth={220}>
    {mine.filter(c => heading(c) === g).map(c => <FormRow key={c.id} label={c.label}
      action={<IconButton icon="undo" iconSize={15} label={`Reset ${c.label}`} tip={c.keys?.length ? `Back to ${c.keys.map(readable).join(', ')}` : 'Back to no keys'}
        style={{ visibility: same(keysOf(c), c.keys ?? []) ? 'hidden' : undefined }} onClick={() => void give(c, c.keys ?? [])} />}>
      <KeysField label={c.label} value={keysOf(c)} note={elsewhere(c)} onLost={lost} onAdd={k => void add(c, k)} onRemove={k => set([[c, keysOf(c).filter(x => x !== k)]])} /></FormRow>)}
  </FormSection>)}</>;
}

export function ShortcutsWindow() {
  const open = useSession(x => x.shortcuts), set = useSession(x => x.set), phone = usePhone(), chosen = useChosenKeys();
  const [area, setArea] = useState<string | null>(null), [q, setQ] = useState('');
  const all = useMemo(() => open ? commands() : [], [open]);
  const reset = async () => { if (await ask({ title: 'Reset all shortcuts?', message: 'Every shortcut goes back to the keys it came with. The keys you added are removed.', action: 'Reset', danger: true })) void keep(new Map()); };
  return <Dialog opened={open} onClose={() => set({ shortcuts: false })} size={940} fullScreen={phone} flush title="Shortcuts" subtitle="Changes are saved immediately">
    {open && <SidebarLayout value={area} onChange={setArea} pages={AREAS.map(a => ({ key: a.id, label: a.label, icon: ICONS[a.id], content: a.id === (area ?? AREAS[0].id) && <>
      <div className={s.tools}><TextField value={q} onChange={setQ} placeholder="Search actions or keys" aria-label="Search shortcuts" style={{ flex: 1 }} />
        <Button disabled={!chosen.size} onClick={() => void reset()}>Reset all</Button></div>
      <List area={a.id} all={all} q={q} /></> }))} />}
  </Dialog>;
}
