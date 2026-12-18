// The Prompts tab: alias groups (each one folder), inside their category when they have one
// ("category/name"), to open and move their prompts; then the unnamed ones.
import { matches, useToolSearch } from '../../app/tools';
import { useState } from 'react';
import { Group, Text } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, usePrompts } from '../../api/queries';
import type { PromptRow } from '../../api/types';
import { natural } from '../../lib/format';
import { useUi } from '../../store/ui';
import { BatchRewrite } from '../prompting/BatchRewrite';
import { Accordion, Button, Check, InlineEdit, SectionTitle, Suggest, TabView, Table, tableText, toastError, useChecks, useGrown } from '../../ui';
import { NoteInput } from '../names/NoteInput';
import { saveCategory } from '../names/aliases';
import { useAliasOptions } from '../names/useAliasOptions';

const setAlias = (hashes: string[], alias: string) => ok(client.PUT('/api/prompts', { body: { hashes, alias } })).then(refresh.names);

function PromptTable({ rows, picked, setPicked, list }: { rows: PromptRow[]; picked: Set<string>; setPicked: (s: Set<string>) => void; list: string[] }) {
  const { shown, more } = useGrown(rows.length);  // thousands of prompts: the first hundred, then more as they are reached
  const c = useChecks(rows.map(p => p.hash), picked, setPicked);
  return <Table stacked><thead><tr><th><Check size="xs" checked={c.all} aria-label="Select all in this list" onChange={c.toggleAll} /></th><th>Hash</th><th>Images</th><th>Prompt</th><th>Name</th><th>Note</th></tr></thead>
    <tbody>{rows.slice(0, shown).map(p => <tr key={p.hash}>
      <td><Check size="xs" aria-label={`Select #${p.short}`} {...c.check(p.hash)} /></td>
      <td className="mono">#{p.short}</td><td className="mono" data-label="Images">{p.count}</td>
      <td className={tableText.prompt} data-row>{p.text}{p.negative && <div className={tableText.negative}>− {p.negative}</div>}</td>
      <td style={{ minWidth: 180 }} data-label="Name"><InlineEdit value={p.alias || ''} placeholder="unnamed" suggestions={list} save={a => ok(client.PUT('/api/prompts/{h}', { params: { path: { h: p.hash } }, body: { alias: a } })).then(refresh.names)} /></td>
      <td style={{ minWidth: 160 }} data-label="Note"><NoteInput kind="prompt" name={p.hash} note={p.note} /></td>
    </tr>)}{shown < rows.length && <tr ref={more}><td colSpan={6} className="muted">{rows.length - shown} more</td></tr>}</tbody></Table>;
}

export function PromptsView() {
  const { data: every } = usePrompts();
  const q = useToolSearch();
  const ps = every && q ? every.filter(p => matches(q, p.alias, p.text, p.negative, p.note, p.hash)) : every;  // searched: the prompts that match, their groups open
  const open = useUi(u => u.openPromptGroups), set = useUi(u => u.set);
  const list = useAliasOptions();
  const [picked, setPicked] = useState(new Set<string>());
  const [bulk, setBulk] = useState('');
  const [rewriting, setRewriting] = useState<string[] | null>(null);  // the selected prompts, in the prompt helper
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
      <Group mb={6}><InlineEdit label="Name" value={alias} suggestions={list} save={a => setAlias(members.map(p => p.hash), a)} /></Group>
      <PromptTable rows={members} picked={picked} setPicked={setPicked} list={list} />
    </Accordion.Panel>
  </Accordion.Item>;
  const searched = q ? [...groups.keys(), ...[...cats.keys()].map(c => 'cat:' + c)] : null;
  const acc = (children: React.ReactNode) => <Accordion value={searched ?? open} onChange={v => { if (!searched) set({ openPromptGroups: v }); }}>{children}</Accordion>;
  return <TabView tools={<>
    <Text size="sm"><b style={{ color: 'var(--cs-ink)' }}>{groups.size}</b> names, {ps.length - un.length} prompts in them{un.length > 0 && <>, <span className="acc">{un.length} unnamed</span></>}</Text>
    <span style={{ flex: 1 }} /><Text size="sm">{picked.size} selected</Text>
    <Button size="compact-sm" title={q ? 'Every prompt found' : 'Every prompt'}
      onClick={() => setPicked(picked.size === ps.length ? new Set() : new Set(ps.map(p => p.hash)))}>{picked.size === ps.length && ps.length ? 'Select none' : 'Select all'}</Button>
    <Suggest size="xs" w={200} placeholder="New name" aria-label="New name for the selected prompts" value={bulk} onChange={setBulk} data={list} />
    <Button size="compact-sm" disabled={!picked.size} onClick={() => setAlias([...picked], bulk).then(() => setPicked(new Set())).catch(toastError)}>Set name</Button>
    <Button size="compact-sm" disabled={!picked.size} onClick={() => setAlias([...picked], '').then(() => setPicked(new Set())).catch(toastError)}>Remove name</Button>
    <Button size="compact-sm" disabled={!picked.size} title="Rewrite with the prompt helper" onClick={() => setRewriting(ps.filter(p => picked.has(p.hash) && p.text).map(p => p.text!))}>Rewrite...</Button>
    {rewriting && <BatchRewrite texts={rewriting} onClose={() => setRewriting(null)} />}</>}>
    <Text size="xs" c="dimmed" mb="sm">Use / for subfolders</Text>
    {acc(top.map(c => {
      const gs = cats.get(c)!;
      if (gs.length === 1 && gs[0][0] === c) return group(c, gs[0][1]);
      gs.sort(([a], [b]) => Number(a !== c) - Number(b !== c) || natural(a, b));
      const all = gs.flatMap(([, ms]) => ms);
      return <Accordion.Item key={'cat:' + c} value={'cat:' + c}>
        <Accordion.Control><b>{c}</b> <Text span size="sm" c="dimmed">{gs.length} names · {all.length} prompt{all.length > 1 ? 's' : ''} · {imgs(all)} images</Text></Accordion.Control>
        <Accordion.Panel>
          <Group mb={6}><InlineEdit label="Category" value={c} save={async n => {
            const r = await saveCategory(c, n);
            if (open.includes('cat:' + c)) set({ openPromptGroups: open.filter(k => k !== 'cat:' + c).concat(r.category ? ['cat:' + r.category] : []) });
          }} /></Group>
          {acc(gs.map(([alias, members]) => group(alias, members, alias === c ? '(main)' : alias.slice(c.length + 1))))}
        </Accordion.Panel>
      </Accordion.Item>;
    }))}
    {un.length > 0 && <><SectionTitle apart>Unnamed</SectionTitle><PromptTable rows={un} picked={picked} setPicked={setPicked} list={list} /></>}
  </TabView>;
}
