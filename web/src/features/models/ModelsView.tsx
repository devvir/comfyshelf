// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names (used in folder names),
// notes, and which family a file is; each file's size, folder and last use, and with an archive or backup folder,
// the moves to and from it and the models only it holds.
import { Text } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, useArchive, useModels } from '../../api/queries';
import type { ModelFile } from '../../api/types';
import { baseName, bytes, day } from '../../lib/format';
import { useUi } from '../../store/ui';
import { Accordion, CopyWords, Dropdown, Group, IconButton, InlineEdit, Notice, Segmented, TabView, Table, ask, tableText, toast, toastError } from '../../ui';
import { isRoot } from '../../app/who';
import { NoteInput } from '../names/NoteInput';
import { matches, useToolSearch } from '../../app/tools';
import { ArchiveStatus } from '../archive/ArchiveStatus';
import { PrefsGroup } from '../settings/Settings';
import { ModelMove } from '../archive/ModelMove';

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

// the file's column takes what is left: the others are kept narrow enough that it stays readable beside a row's buttons
const COLS: Record<string, string[]> = { denoisers: ['', '120px', '180px', '64px', '96px', '100px', '140px', '10%'], loras: ['', '180px', '64px', '96px', '100px', '16%', '140px', '10%'],
  others: ['', '25%', '80px', '200px', '25%'] };
const END = '44px', END_ARCHIVE = '160px';  // the column of a row's own buttons (Delete; with an archive, Always keep and Archive too), for root
const KIND_FOLDERS: Record<string, RegExp> = { denoisers: /^(checkpoints|diffusion_models|unet)\//, loras: /^loras\//, others: /^(?!checkpoints\/|diffusion_models\/|unet\/|loras\/)/ };

/** A model file deleted from the models folder, once confirmed. kind: model, lora, vae or text_encoder. */
async function remove(kind: string, r: ModelFile) {
  const made = r.images ? ` ${r.images} image${r.images === 1 ? ' was' : 's were'} made with this file. The images stay.` : '';
  if (!await ask({ title: `Delete ${baseName(r.file)}?`, message: `The file is deleted from its model folder and cannot be restored.${made}`, action: 'Delete', danger: true })) return;
  try { await ok(client.POST('/api/models/delete', { body: { kind, file: r.file } })); toast(`${baseName(r.file)} deleted.`); } catch (e) { toastError(e); }
  await refresh.models();  // the button is busy until the list no longer has the file
}

export function ModelsView() {
  const picked = useUi(u => u.modelsTab), open = useUi(u => u.openGroups), set = useUi(u => u.set), root = isRoot();
  const sub = (picked as string) === 'archive' || (picked === 'folders' && !root) ? (root ? 'folders' : 'denoisers') : picked;  // the folders' settings are root's
  const { data: m, error } = useModels();
  const { data: arch } = useArchive();
  const archiving = !!arch?.configured;
  const fams = Object.fromEntries(m?.families || []);
  const den = sub === 'denoisers';
  const q = useToolSearch();
  const settings = sub === 'folders';  // the model folders' settings, beside the models they hold
  const onlyArchived = settings ? [] : (arch?.archived ?? []).filter(x => !x.on_disk && KIND_FOLDERS[sub].test(x.rel) && (!q || matches(q, x.rel)));
  const all = !m || settings ? [] : sub === 'others'
    ? m.others.map(g => ({ key: g.kind, label: g.label, files: g.files, kind: g.kind }))
    : (den ? m.denoisers : m.loras).map(g => ({ key: g.key || '?', label: g.label, files: g.files, kind: den ? 'model' : 'lora' }));
  // searched: the files that match, their groups open
  const groups = q ? all.map(g => ({ ...g, files: g.files.filter(r => matches(q, r.file, r.alias, r.note, r.words?.join(' '), g.label)) })).filter(g => g.files.length) : all;
  const head = sub === 'others' ? ['File', 'Used by', 'Size', 'Short name', 'Note']
    : ['File', ...(den ? ['Kind'] : []), 'Family', 'Images', 'Size', 'Last used', ...(den ? [] : ['Trigger words']), 'Short name', 'Note'];
  return <TabView tools={<>
    <Segmented size="sm" value={sub} onChange={v => set({ modelsTab: v })} data={[['denoisers', 'Denoisers'], ['loras', 'LoRAs'], ['others', 'Others'], ...(root ? [['folders', 'Folders'] as ['folders', string]] : [])]} />
    <Text size="sm">Short name</Text></>}>
    {error && <Notice>{String((error as Error).message)}</Notice>}
    {!!m?.unmoved?.length && <Notice tone="warn">
      {`These files were not moved into their family's folder, because a different file with the same name is already there: ${m.unmoved!.join(', ')}.`}</Notice>}
    {root && <ArchiveStatus />}
    {settings && <PrefsGroup group="Models" />}
    {m && !settings && !groups.length && !onlyArchived.length && <Text c="dimmed">{q ? 'No model here matches the search.' : 'No models installed.'}</Text>}
    <Accordion value={q ? groups.map(g => g.key) : open.filter(k => k.startsWith(sub + ':')).map(k => k.slice(sub.length + 1))}
      onChange={v => { if (!q) set({ openGroups: [...open.filter(k => !k.startsWith(sub + ':')), ...v.map(k => sub + ':' + k)] }); }}>
      {groups.map(g => <Accordion.Item key={g.key} value={g.key}>
        <Accordion.Control>{g.label} <Text span size="sm" c="dimmed">{g.files.length}</Text></Accordion.Control>
        <Accordion.Panel>
          <Table fixed stacked><colgroup>{[...COLS[sub], ...(root ? [archiving ? END_ARCHIVE : END] : [])].map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
            <thead><tr>{head.map(h => <th key={h}>{h}</th>)}{root && <th aria-label="Delete" />}</tr></thead>
            <tbody>{g.files.map(r => <tr key={r.file}>
              <td className="mono" title={r.file} data-row>{sub === 'others' ? r.file : baseName(r.file)}{sub !== 'others' && r.file !== baseName(r.file) && <div className={tableText.folder}>{r.file.slice(0, -baseName(r.file).length)}</div>}{!!r.folder && r.folder !== 1 && <div className={tableText.folder}>{`Folder ${r.folder}`}</div>}</td>
              {sub === 'others' ? <><td className={tableText.prompt} data-row data-label="Used by">{r.used_by?.join(', ') || <span className="muted">—</span>}</td>
                <td className="mono" data-label="Size"><Size bytes={r.size} whole={r.complete} /></td></> : <>
                {den && <td className="mono">{r.kind}</td>}<td data-label="Family"><FamilyPick r={r} fams={fams} /></td><td className="mono" data-label="Images">{r.images}</td>
                <td className="mono" data-label="Size"><Size bytes={r.size} whole={r.complete} /></td>
                <td data-label="Last used">{r.last_used ? day(r.last_used) : <span className="muted">—</span>}</td>
                {!den && <td data-label="Trigger words">{r.words?.length ? <CopyWords words={r.words} what="Trigger word" /> : <span className="muted">—</span>}</td>}</>}
              <td data-label="Short name"><Alias kind={g.kind} r={r} /></td><td data-label="Note"><NoteInput kind={g.kind} name={r.short} note={r.note} /></td>
              {root && <td data-end><Group gap={4} wrap="nowrap" justify="flex-end"><ModelMove rel={r.rel} file={r.file} kept={!!r.kept} />
                <IconButton icon="trash" iconSize={16} size="sm" label="Delete" onClick={() => remove(g.kind, r)} /></Group></td>}
            </tr>)}</tbody></Table>
        </Accordion.Panel>
      </Accordion.Item>)}
      {!!onlyArchived.length && <Accordion.Item value="in-the-archive">
        <Accordion.Control>{`In the ${arch?.role ?? 'archive'}`} <Text span size="sm" c="dimmed">{onlyArchived.length}</Text></Accordion.Control>
        <Accordion.Panel>
          <Table fixed stacked><colgroup>{['', '100px', '140px', ...(root ? [END_ARCHIVE] : [])].map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
            <thead><tr>{['File', 'Size', 'Since'].map(h => <th key={h}>{h}</th>)}{root && <th aria-label="Restore" />}</tr></thead>
            <tbody>{onlyArchived.map(x => <tr key={x.rel} data-archived>
              <td className="mono" title={x.rel} data-row>{baseName(x.rel)}<div className={tableText.folder}>{x.rel.slice(0, -baseName(x.rel).length)}</div></td>
              <td className="mono" data-label="Size"><Size bytes={x.size} whole={x.complete} /></td><td data-label="Since">{day(x.archived_at)}</td>
              {root && <td data-end><ModelMove rel={x.rel} file={x.rel} kept={arch!.kept.includes(baseName(x.rel))} onDisk={false} /></td>}
            </tr>)}</tbody></Table>
        </Accordion.Panel>
      </Accordion.Item>}
    </Accordion>
  </TabView>;
}

/** A file's size; a file shorter than its own header says (a download or copy cut short) is marked. */
function Size({ bytes: n, whole }: { bytes?: number | null; whole?: boolean | null }) {
  return <>{bytes(n)}{whole === false && <Text span size="sm" c="red" title="Shorter than its own header says: download or copy it again"> ⚠ Incomplete</Text>}</>;
}
