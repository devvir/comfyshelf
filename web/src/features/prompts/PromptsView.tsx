// The Prompts tab: alias groups (each one folder), inside their category when they have one
// ("category/name"), to open and move their prompts; then the unnamed ones.
import { useEffect, useState } from 'react';
import { Accordion, Autocomplete, Button, Checkbox, Group, Text, TextInput } from '@mantine/core';
import { put } from '../../api/client';
import { refresh, usePrompts } from '../../api/queries';
import type { PromptRow } from '../../api/types';
import { natural } from '../../lib/format';
import { useUi } from '../../store/ui';
import { NoteInput } from '../../components/NoteInput';
import { TabView, tab } from '../../components/TabView';
import { toastError } from '../../components/notify';
import { saveCategory } from '../names/aliases';
import { useAliasOptions } from '../names/useAliasOptions';

/** A text field saved when you leave it (or press Enter), if it changed. */
function SaveOnBlur({ value, save, label, placeholder, list }: { value: string; save: (v: string) => Promise<unknown>; label?: string; placeholder?: string; list?: string[] }) {
  const [v, setV] = useState(value);
  useEffect(() => setV(value), [value]);
  const done = () => { if (v.trim() !== value) save(v.trim()).catch(toastError); };
  const p = { size: 'xs' as const, value: v, label, placeholder, onBlur: done, onKeyDown: (e: React.KeyboardEvent) => { if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); } };
  return list ? <Autocomplete {...p} data={list} limit={30} onChange={setV} /> : <TextInput {...p} onChange={e => setV(e.currentTarget.value)} />;
}

const setAlias = (hashes: string[], alias: string) => put('/api/prompts', { hashes, alias }).then(refresh.names);

function Table({ rows, picked, setPicked, list }: { rows: PromptRow[]; picked: Set<string>; setPicked: (s: Set<string>) => void; list: string[] }) {
  return <table className={tab.list}><thead><tr><th /><th>Hash</th><th>Images</th><th>Prompt</th><th>Alias</th><th>Note</th></tr></thead>
    <tbody>{rows.map(p => <tr key={p.hash}>
      <td><Checkbox size="xs" checked={picked.has(p.hash)} onChange={e => { const n = new Set(picked); if (e.currentTarget.checked) n.add(p.hash); else n.delete(p.hash); setPicked(n); }} /></td>
      <td className="mono">#{p.short}</td><td className="mono">{p.count}</td>
      <td className={tab.t}>{p.text}{p.negative && <div className={tab.neg}>− {p.negative}</div>}</td>
      <td style={{ minWidth: 180 }}><SaveOnBlur value={p.alias || ''} placeholder="unnamed" list={list} save={a => put(`/api/prompts/${encodeURIComponent(p.hash)}`, { alias: a }).then(refresh.names)} /></td>
      <td style={{ minWidth: 160 }}><NoteInput kind="prompt" name={p.hash} note={p.note} /></td>
    </tr>)}</tbody></table>;
}

export function PromptsView() {
  const { data: ps } = usePrompts();
  const open = useUi(u => u.openPromptGroups), set = useUi(u => u.set);
  const list = useAliasOptions();
  const [picked, setPicked] = useState(new Set<string>());
  const [bulk, setBulk] = useState('');
  if (!ps) return <TabView tools={<Text size="sm">Loading…</Text>}>{null}</TabView>;
  const groups = new Map<string, PromptRow[]>();
  for (const p of ps.filter(p => p.alias)) { const l = groups.get(p.alias!); if (l) l.push(p); else groups.set(p.alias!, [p]); }
  const un = ps.filter(p => !p.alias), imgs = (ms: PromptRow[]) => ms.reduce((n, p) => n + p.count, 0);
  // every alias is in a category ("outdoors/park" and "outdoors", its main name, in outdoors): one with more than its main name is a section of its own
  const cats = new Map<string, [string, PromptRow[]][]>();
  for (const [alias, members] of groups) { const c = alias.split('/')[0]; const l = cats.get(c); if (l) l.push([alias, members]); else cats.set(c, [[alias, members]]); }
  const top = [...cats.keys()].sort(natural);
  const group = (alias: string, members: PromptRow[], name = alias) => <Accordion.Item key={alias} value={alias}>
    <Accordion.Control><b>{name}</b> <Text span size="sm" c="dimmed">{members.length} prompt{members.length > 1 ? 's' : ''} · {imgs(members)} images</Text></Accordion.Control>
    <Accordion.Panel>
      <Group mb={6}><SaveOnBlur label="Alias" value={alias} list={list} save={a => setAlias(members.map(p => p.hash), a)} /></Group>
      <Table rows={members} picked={picked} setPicked={setPicked} list={list} />
    </Accordion.Panel>
  </Accordion.Item>;
  const acc = (children: React.ReactNode) => <Accordion multiple variant="separated" value={open} onChange={v => set({ openPromptGroups: v })}>{children}</Accordion>;
  return <TabView tools={<>
    <Text size="sm"><b style={{ color: 'var(--cs-ink)' }}>{groups.size}</b> aliases, {ps.length - un.length} prompts in them{un.length > 0 && <>, <span className="acc">{un.length} unnamed</span></>}</Text>
    <span style={{ flex: 1 }} /><Text size="sm">{picked.size} selected</Text>
    <Autocomplete size="xs" w={200} placeholder="alias" value={bulk} onChange={setBulk} data={list} limit={30} />
    <Button size="compact-sm" disabled={!picked.size} onClick={() => setAlias([...picked], bulk).then(() => setPicked(new Set())).catch(toastError)}>Set alias</Button>
    <Button size="compact-sm" disabled={!picked.size} onClick={() => setAlias([...picked], '').then(() => setPicked(new Set())).catch(toastError)}>Remove alias</Button></>}>
    <Text size="xs" c="dimmed" mb="sm">Alias = folder: "category/name" is a folder inside the category's. Run Move after changes.</Text>
    {acc(top.map(c => {
      const gs = cats.get(c)!;
      if (gs.length === 1 && gs[0][0] === c) return group(c, gs[0][1]);
      gs.sort(([a], [b]) => Number(a !== c) - Number(b !== c) || natural(a, b));
      const all = gs.flatMap(([, ms]) => ms);
      return <Accordion.Item key={'cat:' + c} value={'cat:' + c}>
        <Accordion.Control><b>{c}</b> <Text span size="sm" c="dimmed">{gs.length} names · {all.length} prompt{all.length > 1 ? 's' : ''} · {imgs(all)} images</Text></Accordion.Control>
        <Accordion.Panel>
          <Group mb={6}><SaveOnBlur label="Category" value={c} save={async n => {
            const r = await saveCategory(c, n);
            if (open.includes('cat:' + c)) set({ openPromptGroups: open.filter(k => k !== 'cat:' + c).concat(r.category ? ['cat:' + r.category] : []) });
          }} /></Group>
          {acc(gs.map(([alias, members]) => group(alias, members, alias === c ? '(main)' : alias.slice(c.length + 1))))}
        </Accordion.Panel>
      </Accordion.Item>;
    }))}
    {un.length > 0 && <><h3 className={tab.title}>Unnamed</h3><Table rows={un} picked={picked} setPicked={setPicked} list={list} /></>}
  </TabView>;
}
