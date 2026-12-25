// Library > Clean up: what nothing in the space uses any more (no kept, trashed or queued image), listed by kind and
// deleted on demand (app/cleanup.py).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import { count } from '../../lib/format';
import { ask, Button, SectionTitle, TabView, Text, toast, toastError } from '../../ui';
import { isRoot } from '../../app/who';
import { Partials } from './Partials';
import s from './CleanupView.module.css';

const KEY = ['cleanup'];
const read = () => ok(client.GET('/api/cleanup'));
type Kind = 'prompts' | 'collections' | 'tags' | 'leftovers';
const KINDS: { kind: Kind; title: string; about: string; one: string; many: string }[] = [
  { kind: 'prompts', title: 'Prompts', about: 'Prompts with no image or video left. Their names, tags and notes go with them.', one: 'prompt', many: 'prompts' },
  { kind: 'collections', title: 'Collections', about: 'Collections that only deleted files or unused prompts were in.', one: 'collection', many: 'collections' },
  { kind: 'tags', title: 'Tags', about: 'Tags that only deleted files or unused prompts had.', one: 'tag', many: 'tags' },
  { kind: 'leftovers', title: 'Other leftovers', about: 'Stars, flaws and other values that deleted files still had.', one: 'value', many: 'values' },
];
const said = (n: number, one: string, many: string) => `${count(n)} ${n === 1 ? one : many}`;

async function clean(kinds: Kind[], what: string) {
  if (!await ask({ title: `Delete ${what}?`, message: `${what[0].toUpperCase()}${what.slice(1)} will be deleted. No image or video uses them.`, action: 'Delete', danger: true })) return;
  try {
    const gone = await ok(client.POST('/api/cleanup', { body: { kinds } }));
    const parts = KINDS.filter(k => gone[k.kind]).map(k => said(gone[k.kind]!, k.one, k.many));
    toast(parts.length ? `Deleted ${parts.join(', ')}.` : 'Nothing was left to delete.');
  } catch (e) { toastError(e); }
  await queryClient.invalidateQueries({ queryKey: KEY });
  refresh.names(); refresh.labels();
}

export function CleanupView() {
  const { data } = useQuery({ queryKey: KEY, queryFn: read, staleTime: 0 });
  if (!data) return <TabView tools={<Text size="sm">Looking for unused items…</Text>}>{null}</TabView>;
  const any = KINDS.filter(k => data[k.kind].n > 0);
  const all = any.map(k => said(data[k.kind].n, k.one, k.many)).join(', ');
  return <TabView tools={<>
    <Text size="sm">{any.length ? `Unused: ${all}` : 'Nothing unused. Every prompt, collection and tag is used by an image or video.'}</Text>
    <span style={{ flex: 1 }} />
    <Button size="compact-sm" tone="danger" disabled={!any.length} onClick={() => clean(any.map(k => k.kind), all)}>Delete all unused</Button>
  </>}>
    <Text size="xs" c="dimmed" mb="sm">Kept, trashed and queued files keep what they use.</Text>
    {KINDS.map(k => { const u = data[k.kind]; return <section key={k.kind} className={s.kind} aria-label={k.title}>
      <SectionTitle apart>{k.title}<Button size="compact-xs" tone="danger" disabled={!u.n} onClick={() => clean([k.kind], said(u.n, k.one, k.many))}>
        {u.n ? `Delete ${said(u.n, k.one, k.many)}` : 'None unused'}</Button></SectionTitle>
      <Text size="xs" c="dimmed">{k.about}</Text>
      {u.names.length > 0 && <div className={s.names}>{u.names.map(n => <span key={n} className={s.name}>{n}</span>)}
        {u.n > u.names.length && <span className={s.more}>{count(u.n - u.names.length)} more</span>}</div>}
    </section>; })}
    {isRoot() && <Partials />}
  </TabView>;
}
