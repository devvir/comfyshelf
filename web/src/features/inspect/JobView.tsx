// An Inspect job in the side panel: each image it looks at, and each of its checkers: the model and settings it runs
// with, whether it waits, runs or is done, and what it found once it has. Read again as the job moves on.
import { useEffect, useRef } from 'react';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { dur } from '../../lib/format';
import { gathered, onEvent } from '../../lib/events';
import { session } from '../../store/session';
import { Hint, KeyValues, Tag, Text, TextBlock } from '../../ui';
import { flawName } from './Found';
import s from './Inspect.module.css';

type Job = components['schemas']['InspectJob'];
type Check = components['schemas']['InspectCheck'];

const RULE: Record<string, string> = { any: 'Flagged when any checker flags it', all: 'Flagged when all checkers flag it' };
const STATE: Record<string, string> = { waiting: 'Waiting', running: 'Running', done: 'Done' };

function found(c: Check): string | null {
  if (c.verdict === 'flagged') return `Flawed: ${(c.flaws ?? []).map(flawName).join(', ') || 'other'}`;
  return c.verdict === 'clean' ? 'No flaws found' : c.verdict === 'failed' ? 'Could not look' : c.verdict === 'skipped' ? 'Did not look' : null;
}

// the job moved on (another node at work): what its checkers found so far, read again (not at every step of a node)
const again = gathered(() => void queryClient.invalidateQueries({ queryKey: [K.task] }), 800);

export function InspectJobView({ id, job }: { id: string; job: Job }) {
  const node = useRef<string | null>(null);  // the node last seen at work
  useEffect(() => onEvent('job.progress', e => {
    if (e.data.id !== id) return;
    const now = String((e.data.progress as { node?: unknown } | undefined)?.node ?? '');
    if (now !== node.current) { node.current = now; again(); }
  }), [id]);
  const images = job.images ?? [], more = job.more ?? 0, n = images.length + more;
  return <div className={s.job}>
    <Text size="sm" c="dimmed">{n} {n === 1 ? 'file' : 'files'}{job.rule ? ` · ${RULE[job.rule] ?? job.rule}` : ''}</Text>
    {images.map((im, i) => <section key={im.id ?? i} className={s.jobImage} data-image={im.id ?? undefined}>
      <header>
        {im.thumb ? <button type="button" className={s.jobThumb} aria-label={`Open ${im.name ?? 'the file'}`} title="Open" onClick={() => session().set({ detail: { kind: 'image', id: im.id! } })}>
          <img src={im.thumb} alt="" loading="lazy" /></button> : <div className={s.jobThumb} />}
        <div style={{ minWidth: 0 }}>
          <div className={s.jobName} title={im.name ?? undefined}>{im.name ?? 'No longer in the library'}</div>
          <Text size="xs" c="dimmed">{[im.width && im.height ? `${im.width}×${im.height}` : null, im.duration ? dur(im.duration) : null].filter(Boolean).join(' · ')}</Text>
        </div>
      </header>
      {(im.checks ?? []).map(c => <div key={c.id} className={s.jobCheck} data-checker={c.id} data-state={c.state}>
        <div className={s.jobCheckHead}>
          <b>{c.label}</b>{c.model && <Text span size="xs" c="dimmed">{c.model}</Text>}
          <span className={s.headEnd}>{found(c) ? <Text span size="sm" className={c.verdict === 'flagged' || c.verdict === 'failed' ? 'warn' : undefined}>{found(c)}</Text>
            : <Tag>{STATE[c.state] ?? c.state}</Tag>}</span>
        </div>
        {c.said ? <TextBlock maxHeight="18vh">{c.said}</TextBlock> : null}
        {!!c.options?.length && <KeyValues compact rows={c.options.map(([k, v]) => [k, v || '—'] as [string, string])} />}
      </div>)}
    </section>)}
    {more > 0 && <Hint>And {more} more.</Hint>}
  </div>;
}
