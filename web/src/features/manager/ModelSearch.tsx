// Finding a model to download: one search across the sources enabled in the settings (ComfyUI-Manager's list,
// Hugging Face, Civitai...), what each found, and an action per model (Download, unless the caller says otherwise).
import type { ReactNode } from 'react';
import { useDebouncedValue } from '../../ui';
import { useModelCatalog } from '../../api/queries';
import type { components } from '../../api/schema';
import { Button, Code, Hint, Link, Notice, Table, Tag, TextField } from '../../ui';
import { download } from './actions';
import s from './ManagerView.module.css';

export type FoundModel = components['schemas']['CatalogModel'];

export function ModelSearch({ q, setQ, action, autoFocus }: { q: string; setQ: (q: string) => void; action?: (m: FoundModel) => ReactNode; autoFocus?: boolean }) {
  const [term] = useDebouncedValue(q, 400);
  const { data, error, isFetching } = useModelCatalog(term);
  const failed = Object.entries(data?.failed ?? {});
  return <>
    <TextField placeholder="Search models" value={q} onChange={setQ} w={420} maw="100%" data-autofocus={autoFocus || undefined} aria-label="Search models" />
    {error ? <Notice>{String((error as Error).message)}</Notice> : <>
      {failed.length > 0 && <Hint mt={4}>Not answering: {failed.map(([k]) => data?.labels[k] ?? k).join(', ')}</Hint>}
      <Table stacked className={s.found} data-loading={isFetching || undefined}>
        <tbody>{data?.found.map(m => <tr key={m.url}>
          <td>{m.page ? <Link href={m.page}>{m.name}</Link> : m.name}<Hint>{[m.type, m.base, m.size].filter(Boolean).join(' · ')}</Hint></td>
          <td className={s.desc} data-row>{m.description}</td>
          <td><Tag>{data.labels[m.source ?? ''] ?? m.source}</Tag></td>
          <td><Code>{m.folder}</Code></td>
          <td className={s.actions} data-end>{action ? action(m) : <Button size="xs" onClick={() => download(m.url, m.folder, m.filename)}>Download</Button>}</td>
        </tr>)}
        {data && !data.found.length && !isFetching && <tr><td className="muted">{term ? 'Nothing found' : 'Type to search'}</td></tr>}</tbody>
      </Table>
    </>}
  </>;
}
