// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names (used in folder names),
// notes, and which family a file is.
import { Text } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, useModels } from '../../api/queries';
import type { ModelFile } from '../../api/types';
import { baseName } from '../../lib/format';
import { useUi } from '../../store/ui';
import { Accordion, CopyWords, Dropdown, IconButton, InlineEdit, Notice, Segmented, TabView, Table, ask, tableText, toast, toastError } from '../../ui';
import { isRoot } from '../../app/who';
import { NoteInput } from '../names/NoteInput';
import { matches, useToolSearch } from '../../app/tools';

function Alias({ kind, r }: { kind: string; r: ModelFile }) {
  return <InlineEdit value={r.alias} placeholder={r.short} save={alias => ok(client.PUT('/api/aliases', { body: { kind, name: r.short, alias } })).then(refresh.names)} />;
}

function FamilyPick({ r, fams }: { r: ModelFile; fams: Record<string, string> }) {
  const how: Record<string, string> = { folder: 'from its folder', name: 'from its name', images: 'from its images' };  // how the family was told
  const auto = r.source && r.source !== 'set' ? `${r.family ? fams[r.family] || r.family : '?'}, ${how[r.source] ?? r.source}` : 'unknown';
  const data = [{ value: '', label: `auto: ${r.source === 'set' ? 'reset' : auto}` }, ...Object.entries(fams).map(([value, label]) => ({ value, label })).sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: 'base', numeric: true })),
    { value: 'none', label: 'Not a model' }];  // A to Z; Not a model last
  return <Dropdown size="xs" value={r.source === 'set' ? r.family || 'none' : ''} data={data.slice(1)} auto={data[0].label}
    onChange={async v => { try { await ok(client.PUT('/api/models/family', { body: { file: r.file, family: v || null } })); toast('Family set'); refresh.models(); } catch (e) { toastError(e); } }} />;
}

const COLS: Record<string, string[]> = { denoisers: ['', '140px', '230px', '80px', '220px', '25%'], loras: ['', '200px', '70px', '20%', '180px', '16%'], others: ['', '30%', '220px', '30%'] };
const END = '44px';  // the column of a row's own button (Delete), for root

/** A model file deleted from the models folder, once confirmed. kind: model, lora, vae or text_encoder. */
async function remove(kind: string, r: ModelFile) {
  const made = r.images ? ` ${r.images} image${r.images === 1 ? ' was' : 's were'} made with this file. The images stay.` : '';
  if (!await ask({ title: `Delete ${baseName(r.file)}?`, message: `The file is deleted from the models folder and cannot be restored.${made}`, action: 'Delete', danger: true })) return;
  try { await ok(client.POST('/api/models/delete', { body: { kind, file: r.file } })); toast(`${baseName(r.file)} deleted.`); } catch (e) { toastError(e); }
  await refresh.models();  // the button is busy until the list no longer has the file
}

export function ModelsView() {
  const sub = useUi(u => u.modelsTab), open = useUi(u => u.openGroups), set = useUi(u => u.set);
  const { data: m, error } = useModels();
  const fams = Object.fromEntries(m?.families || []);
  const den = sub === 'denoisers';
  const q = useToolSearch(), root = isRoot();
  const all = !m ? [] : sub === 'others'
    ? m.others.map(g => ({ key: g.kind, label: g.label, files: g.files, kind: g.kind }))
    : (den ? m.denoisers : m.loras).map(g => ({ key: g.key || '?', label: g.label, files: g.files, kind: den ? 'model' : 'lora' }));
  // searched: the files that match, their groups open
  const groups = q ? all.map(g => ({ ...g, files: g.files.filter(r => matches(q, r.file, r.alias, r.note, r.words?.join(' '), g.label)) })).filter(g => g.files.length) : all;
  const head = sub === 'others' ? ['File', 'Used by', 'Short name', 'Note'] : ['File', ...(den ? ['Kind'] : []), 'Family', 'Images', ...(den ? [] : ['Trigger words']), 'Short name', 'Note'];
  return <TabView tools={<>
    <Segmented size="sm" value={sub} onChange={v => set({ modelsTab: v })} data={[['denoisers', 'Denoisers'], ['loras', 'LoRAs'], ['others', 'Others']]} />
    <Text size="sm">Short name</Text></>}>
    {error && <Notice>{String((error as Error).message)}</Notice>}
    {!!m?.unmoved?.length && <Notice tone="warn">
      {`These files were not moved into their family's folder, because a different file with the same name is already there: ${m.unmoved!.join(', ')}.`}</Notice>}
    {m && !groups.length && <Text c="dimmed">{q ? 'No model here matches the search.' : 'No models installed.'}</Text>}
    <Accordion value={q ? groups.map(g => g.key) : open.filter(k => k.startsWith(sub + ':')).map(k => k.slice(sub.length + 1))}
      onChange={v => { if (!q) set({ openGroups: [...open.filter(k => !k.startsWith(sub + ':')), ...v.map(k => sub + ':' + k)] }); }}>
      {groups.map(g => <Accordion.Item key={g.key} value={g.key}>
        <Accordion.Control>{g.label} <Text span size="sm" c="dimmed">{g.files.length}</Text></Accordion.Control>
        <Accordion.Panel>
          <Table fixed stacked><colgroup>{[...COLS[sub], ...(root ? [END] : [])].map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
            <thead><tr>{head.map(h => <th key={h}>{h}</th>)}{root && <th aria-label="Delete" />}</tr></thead>
            <tbody>{g.files.map(r => <tr key={r.file}>
              <td className="mono" title={r.file} data-row>{sub === 'others' ? r.file : baseName(r.file)}{sub !== 'others' && r.file !== baseName(r.file) && <div className={tableText.folder}>{r.file.slice(0, -baseName(r.file).length)}</div>}</td>
              {sub === 'others' ? <td className={tableText.prompt} data-row data-label="Used by">{r.used_by?.join(', ') || <span className="muted">—</span>}</td> : <>
                {den && <td className="mono">{r.kind}</td>}<td data-label="Family"><FamilyPick r={r} fams={fams} /></td><td className="mono" data-label="Images">{r.images}</td>
                {!den && <td data-label="Trigger words">{r.words?.length ? <CopyWords words={r.words} what="Trigger word" /> : <span className="muted">—</span>}</td>}</>}
              <td data-label="Short name"><Alias kind={g.kind} r={r} /></td><td data-label="Note"><NoteInput kind={g.kind} name={r.short} note={r.note} /></td>
              {root && <td data-end><IconButton icon="trash" iconSize={16} size="sm" label="Delete" onClick={() => remove(g.kind, r)} /></td>}
            </tr>)}</tbody></Table>
        </Accordion.Panel>
      </Accordion.Item>)}
    </Accordion>
  </TabView>;
}
