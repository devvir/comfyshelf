// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names (used in folder names),
// notes, and which family a file is.
import { useEffect, useState } from 'react';
import { Accordion, Alert, SegmentedControl, Select, Text, TextInput } from '@mantine/core';
import { put } from '../../api/client';
import { refresh, useModels } from '../../api/queries';
import type { ModelFile } from '../../api/types';
import { baseName } from '../../lib/format';
import { useUi } from '../../store/ui';
import { NoteInput } from '../../components/NoteInput';
import { TabView, tab } from '../../components/TabView';
import { toast, toastError } from '../../components/notify';

function Alias({ kind, r }: { kind: string; r: ModelFile }) {
  const [v, setV] = useState(r.alias), [saved, setSaved] = useState(false);
  useEffect(() => setV(r.alias), [r.alias]);
  const save = async () => {
    if (v === r.alias) return;
    try { await put('/api/aliases', { kind, name: r.short, alias: v }); setSaved(true); refresh.names(); } catch (e) { toastError(e); }
  };
  return <TextInput size="xs" value={v} placeholder={r.short} onChange={e => { setV(e.currentTarget.value); setSaved(false); }} onBlur={save}
    onKeyDown={e => { if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }} styles={saved ? { input: { borderColor: 'var(--cs-acc)' } } : undefined} />;
}

function FamilyPick({ r, fams }: { r: ModelFile; fams: Record<string, string> }) {
  const auto = r.source && r.source !== 'set' ? `${r.family ? fams[r.family] || r.family : '?'} (${r.source})` : 'unknown';
  const data = [{ value: '', label: `auto: ${r.source === 'set' ? 'reset' : auto}` }, ...Object.entries(fams).map(([value, label]) => ({ value, label })), { value: 'none', label: 'Not a model' }];
  return <Select size="xs" value={r.source === 'set' ? r.family || 'none' : ''} data={data} allowDeselect={false}
    onChange={async v => { try { await put('/api/models/family', { file: r.file, family: v || null }); toast('Family set'); refresh.models(); } catch (e) { toastError(e); } }} />;
}

const COLS: Record<string, string[]> = { denoisers: ['', '140px', '230px', '80px', '220px', '25%'], loras: ['', '230px', '80px', '220px', '30%'], others: ['', '30%', '220px', '30%'] };

export function ModelsView() {
  const sub = useUi(u => u.modelsTab), open = useUi(u => u.openGroups), set = useUi(u => u.set);
  const { data: m, error } = useModels();
  const fams = Object.fromEntries(m?.families || []);
  const den = sub === 'denoisers';
  const groups = !m ? [] : sub === 'others'
    ? m.others.map(g => ({ key: g.kind, label: g.label, files: g.files, kind: g.kind }))
    : (den ? m.denoisers : m.loras).map(g => ({ key: g.key || '?', label: g.label, files: g.files, kind: den ? 'model' : 'lora' }));
  const head = sub === 'others' ? ['File', 'Used by', 'Short name', 'Note'] : ['File', ...(den ? ['Kind'] : []), 'Family', 'Images', 'Short name', 'Note'];
  return <TabView tools={<>
    <SegmentedControl size="sm" value={sub} onChange={v => set({ modelsTab: v as typeof sub })}
      data={[{ value: 'denoisers', label: 'Denoisers' }, { value: 'loras', label: 'LoRAs' }, { value: 'others', label: 'Others' }]} />
    <Text size="sm">Short name: used in folder names</Text></>}>
    {error && <Alert color="red">{String((error as Error).message)}</Alert>}
    {m && !groups.length && <Text c="dimmed">Nothing in ComfyUI</Text>}
    <Accordion multiple variant="separated" value={open.filter(k => k.startsWith(sub + ':')).map(k => k.slice(sub.length + 1))}
      onChange={v => set({ openGroups: [...open.filter(k => !k.startsWith(sub + ':')), ...v.map(k => sub + ':' + k)] })}>
      {groups.map(g => <Accordion.Item key={g.key} value={g.key}>
        <Accordion.Control>{g.label} <Text span size="sm" c="dimmed">{g.files.length}</Text></Accordion.Control>
        <Accordion.Panel>
          <table className={`${tab.list} ${tab.fixed}`}><colgroup>{COLS[sub].map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
            <thead><tr>{head.map(h => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{g.files.map(r => <tr key={r.file}>
              <td className="mono" title={r.file}>{sub === 'others' ? r.file : baseName(r.file)}{sub !== 'others' && r.file !== baseName(r.file) && <div className={tab.dir}>{r.file.slice(0, -baseName(r.file).length)}</div>}</td>
              {sub === 'others' ? <td className={tab.t}>{r.used_by?.join(', ') || <span className="muted">—</span>}</td> : <>
                {den && <td className="mono">{r.kind}</td>}<td><FamilyPick r={r} fams={fams} /></td><td className="mono">{r.images}</td></>}
              <td><Alias kind={g.kind} r={r} /></td><td><NoteInput kind={g.kind} name={r.short} note={r.note} /></td>
            </tr>)}</tbody></table>
        </Accordion.Panel>
      </Accordion.Item>)}
    </Accordion>
  </TabView>;
}
