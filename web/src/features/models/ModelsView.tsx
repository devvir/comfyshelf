// The Models tab: denoisers and LoRAs by family, VAEs and text encoders; short names (used in folder names),
// notes, and which family a file is; each file's size, where it is and last use, and with an archive or backup
// folder, the moves to and from it. A model only the store holds is in its family's list like any other, its row
// saying so (one list: a model is found in one place wherever it is).
import { Text } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, useArchive, useModels } from '../../api/queries';
import type { ModelFile } from '../../api/types';
import { baseName, bytes, day } from '../../lib/format';
import { useUi } from '../../store/ui';
import { Accordion, Button, CopyWords, Dropdown, Group, IconButton, InlineEdit, MultiPicker, Notice, Segmented, Stack, TabView, Table, ask, tableText, toast, toastError } from '../../ui';
import { isRoot } from '../../app/who';
import { NoteInput } from '../names/NoteInput';
import { matches, useToolSearch } from '../../app/tools';
import { ArchiveStatus } from '../archive/ArchiveStatus';
import { PrefsGroup } from '../settings/Settings';
import { ModelMove } from '../archive/ModelMove';
import { deleteStored } from '../archive/actions';
import { Costs } from './Costs';

function Alias({ kind, r }: { kind: string; r: ModelFile }) {
  return <InlineEdit value={r.alias} placeholder={r.short} save={alias => ok(client.PUT('/api/aliases', { body: { kind, name: r.short, alias } })).then(refresh.names)} />;
}

function FamilyPick({ r, fams }: { r: ModelFile; fams: Record<string, string> }) {
  const how: Record<string, string> = { file: 'from the file', civitai: 'from Civitai', folder: 'from its folder', name: 'from its name', images: 'from what it made' };  // how the family was told
  const auto = r.source && r.source !== 'set' ? `${r.family ? fams[r.family] || r.family : '?'}, ${how[r.source] ?? r.source}` : 'unknown';
  const data = [{ value: '', label: `auto: ${r.source === 'set' ? 'reset' : auto}` }, ...Object.entries(fams).map(([value, label]) => ({ value, label })).sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: 'base', numeric: true })),
    { value: 'none', label: 'Not a model' }];  // A to Z; Not a model last
  return <Dropdown size="xs" value={r.source === 'set' ? r.family || 'none' : ''} data={data.slice(1)} auto={data[0].label}
    onChange={async v => { try { await ok(client.PUT('/api/models/family', { body: { file: r.file, family: v || null } })); toast('Family set'); refresh.models(); } catch (e) { toastError(e); } }} />;
}

/** A main model used by default for its family, for each kind it makes (app/defaults.py): templates start on it. */
function UseByDefault({ r, labels, root }: { r: ModelFile; labels: Record<string, string>; root: boolean }) {
  const on = (r.default_for ?? []).length > 0;
  const kinds = (r.default_for ?? []).map(k => labels[k] ?? k).join(', ');
  return <Button size="compact-xs" tone={on ? 'primary' : 'default'} aria-pressed={on} disabled={!root}
    title={on ? `Templates of its family start on it: ${kinds}` : 'Templates of its family start on it'}
    onClick={async () => { try { await ok(client.PUT('/api/models/default', { body: { file: r.file, on: !on } })); refresh.models(); } catch (e) { toastError(e); } }}>
    {on ? 'Used by default' : 'Use by default'}</Button>;
}

/** What a model makes, where its family makes more than one kind: ComfyShelf's guess (auto), or what root says. */
function MakesPick({ r, kinds, labels }: { r: ModelFile; kinds: string[]; labels: Record<string, string> }) {
  const how: Record<string, string> = { template: 'from its templates', name: 'from its name', file: 'from the file', civitai: 'from Civitai', family: 'its family' };
  const made = r.makes ?? [], said = r.makes_source === 'set', auto = said ? 'reset' : made.map(k => labels[k] ?? k).join(', ') || '?';
  return <MultiPicker label="Makes" options={kinds.map(k => [k, labels[k] ?? k])} value={said ? made : null} auto={auto} why={said ? undefined : how[r.makes_source ?? '']}
    onChange={async v => { try { await ok(client.PUT('/api/models/makes', { body: { file: r.file, makes: v } })); refresh.models(); } catch (e) { toastError(e); } }} />;
}

// the file's column takes what is left: the others are kept narrow enough that it stays readable beside a row's buttons
const COLS: Record<string, string[]> = { denoisers: ['', '120px', '180px', '64px', '96px', '100px', '140px', '10%'], loras: ['', '180px', '64px', '96px', '100px', '16%', '140px', '10%'],
  others: ['', '25%', '80px', '200px', '25%'] };
const END = '44px', END_ARCHIVE = '160px';  // the column of a row's own buttons (Delete; with an archive, Always keep and Archive too), for root

/** A model file deleted from the models folder (or, only the store holding it, from the store), once confirmed. kind:
 * model, lora, vae or text_encoder. */
async function remove(kind: string, r: ModelFile, store: string) {
  if (r.folder == null && r.rel) {
    if (!await ask({ title: `Delete ${baseName(r.file)}?`, message: `The ${store} folder has the only copy of this file. The file is deleted from the ${store} folder and cannot be restored.`, action: 'Delete', danger: true })) return;
    await deleteStored([r.rel]);
    await refresh.models();
    return;
  }
  const made = r.images ? ` ${r.images === 1 ? 'One image or video was' : `${r.images} images and videos were`} made with this model. ${r.images === 1 ? 'That file stays' : 'Those files stay'} in the gallery.` : '';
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
  const store = arch?.role ?? 'archive';
  const all = !m || settings ? [] : sub === 'others'
    ? m.others.map(g => ({ key: g.kind, label: g.label, files: g.files, kind: g.kind }))
    : (den ? m.denoisers : m.loras).map(g => ({ key: g.key || '?', label: g.label, files: g.files, kind: den ? 'model' : 'lora' }));
  // searched: the files that match, their groups open
  const groups = q ? all.map(g => ({ ...g, files: g.files.filter(r => matches(q, r.file, r.alias, r.note, r.words?.join(' '), g.label)) })).filter(g => g.files.length) : all;
  const head = sub === 'others' ? ['File', 'Used by', 'Size', 'Short name', 'Note']
    : ['File', ...(den ? ['Kind'] : []), 'Family', 'Made', 'Size', 'Last used', ...(den ? [] : ['Trigger words']), 'Short name', 'Note'];
  return <TabView tools={<>
    <Segmented size="sm" value={sub} onChange={v => set({ modelsTab: v })} data={[['denoisers', 'Denoisers'], ['loras', 'LoRAs'], ['others', 'Others'], ...(root ? [['folders', 'Folders'] as ['folders', string]] : [])]} />
    <Text size="sm">Short name</Text></>}>
    {error && <Notice>{String((error as Error).message)}</Notice>}
    {!!m?.unmoved?.length && <Notice tone="warn">
      {`These files were not moved into their family's folder, because a different file with the same name is already there: ${m.unmoved!.join(', ')}.`}</Notice>}
    {root && <ArchiveStatus />}
    {settings && <PrefsGroup group="Models" />}
    {m && !settings && !groups.length && <Text c="dimmed">{q ? 'No model here matches the search.' : 'No models installed.'}</Text>}
    <Accordion value={q ? groups.map(g => g.key) : open.filter(k => k.startsWith(sub + ':')).map(k => k.slice(sub.length + 1))}
      onChange={v => { if (!q) set({ openGroups: [...open.filter(k => !k.startsWith(sub + ':')), ...v.map(k => sub + ':' + k)] }); }}>
      {groups.map(g => <Accordion.Item key={g.key} value={g.key}>
        <Accordion.Control>{g.label} <Text span size="sm" c="dimmed">{g.files.length}</Text></Accordion.Control>
        <Accordion.Panel>
          <Table fixed stacked><colgroup>{[...COLS[sub], ...(root ? [archiving ? END_ARCHIVE : END] : [])].map((w, i) => <col key={i} style={w ? { width: w } : undefined} />)}</colgroup>
            <thead><tr>{head.map(h => <th key={h}>{h}</th>)}{root && <th aria-label="Delete" />}</tr></thead>
            <tbody>{g.files.map(r => <tr key={r.file}>
              <td className="mono" title={r.file} data-row>{sub === 'others' ? r.file : baseName(r.file)}{sub !== 'others' && r.file !== baseName(r.file) && <div className={tableText.folder}>{r.file.slice(0, -baseName(r.file).length)}</div>}{r.folder == null && r.rel
                ? <div className={tableText.folder}>{`Only in the ${store} folder${r.stored_at ? ` since ${day(r.stored_at)}` : ''}`}</div>
                : !!r.folder && r.folder !== 1 && <div className={tableText.folder}>{`Folder ${r.folder}${r.archived ? `, and in the ${store} folder` : ''}`}</div>}
              {r.folder === 1 && r.archived && <div className={tableText.folder}>{`Also in the ${store} folder`}</div>}
              {sub !== 'others' && den && r.can_default && <div><UseByDefault r={r} labels={m?.kind_labels ?? {}} root={root} /></div>}
              {sub === 'others' && r.versions && <div><Button size="compact-xs" tone={r.chosen ? 'primary' : 'default'} aria-pressed={!!r.chosen}
                title={r.chosen ? 'Used in place of its other versions' : 'Use in place of its other versions'} disabled={!root}
                onClick={async () => { try { await ok(client.PUT('/api/models/use', { body: { file: r.file, on: !r.chosen } })); refresh.models(); } catch (e) { toastError(e); } }}>
                {r.chosen ? 'Used by default' : 'Use by default'}</Button></div>}</td>
              {sub === 'others' ? <><td className={tableText.prompt} data-row data-label="Used by">{r.used_by?.join(', ') || <span className="muted">—</span>}</td>
                <td className="mono" data-label="Size"><Size r={r} /></td></> : <>
                {den && <td className="mono">{r.kind}</td>}<td data-label="Family"><Stack gap={4}><FamilyPick r={r} fams={fams} />
                  {den && r.family && m?.makes?.[r.family] && (root
                    ? <MakesPick r={r} kinds={m.makes[r.family]} labels={m.kind_labels ?? {}} />
                    : <Text size="xs" c="dimmed">{(r.makes ?? []).map(k => m.kind_labels?.[k] ?? k).join(', ')}</Text>)}</Stack></td><td className="mono" data-label="Made">{r.images}</td>
                <td className="mono" data-label="Size"><Size r={r} /></td>
                <td data-label="Last used">{r.last_used ? day(r.last_used) : <span className="muted">—</span>}</td>
                {!den && <td data-label="Trigger words">{r.words?.length ? <CopyWords words={r.words} what="Trigger word" /> : <span className="muted">—</span>}</td>}</>}
              <td data-label="Short name"><Alias kind={g.kind} r={r} /></td><td data-label="Note"><NoteInput kind={g.kind} name={r.short} note={r.note} /></td>
              {root && <td data-end><Group gap={4} wrap="nowrap" justify="flex-end"><ModelMove rel={r.rel} file={r.file} kept={!!r.kept} onDisk={r.folder != null} />
                <IconButton icon="trash" iconSize={16} size="sm" label="Delete" onClick={() => remove(g.kind, r, store)} /></Group></td>}
            </tr>)}</tbody></Table>
        </Accordion.Panel>
      </Accordion.Item>)}
    </Accordion>
  </TabView>;
}

/** A file's size, and what it costs here; a file shorter than its own header says (a download or copy cut short) is marked. */
function Size({ r }: { r: ModelFile }) {
  return <><span title={r.cost ?? undefined}>{bytes(r.size)}</span>{r.complete === false && <Text span size="sm" c="red" title="Shorter than its own header says: download or copy it again"> ⚠ Incomplete</Text>}
    <Costs cost={r.cost} heavy={r.heavy} /></>;
}
