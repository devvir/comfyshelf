import { useCallback, useEffect, useState } from 'react';
import type { ProjectSummary } from './model';
import { timecode } from './model';
import { useEditor } from './state/context';
import { Button } from './ui/Button';

/** The projects, newest change first: open one, start one from media, or delete one. */
export function ProjectList({ onProject }: { onProject: (id: string | null) => void }) {
  const e = useEditor();
  const [list, setList] = useState<ProjectSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const load = useCallback(() => e.client.projects().then(setList, (err) => setError(String(err.message ?? err))), [e]);
  useEffect(() => { void load(); }, [load]);
  const create = async () => {
    const sources = e.host.pickMedia ? await e.host.pickMedia('any', true) : [];
    if (e.host.pickMedia && !sources.length) return;  // the picker was closed: no project
    setCreating(true);
    try {
      const doc = await e.client.create({ name: 'Untitled', sources });
      onProject(doc.project.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setCreating(false);
    }
  };
  const remove = async (p: ProjectSummary) => {
    setList((l) => l?.filter((x) => x.id !== p.id) ?? null);  // gone at once; brought back if the server refuses
    await e.client.remove(p.id).catch((err) => { setError(err.message); void load(); });
  };
  return (
    <div className="reel-projects">
      <div className="reel-projects-head">
        <h2>Video projects</h2>
        <Button icon="plus" tone="primary" tip="A new project from media" busy={creating} onClick={() => void create()}>New project</Button>
      </div>
      {error && <p className="reel-error">{error}</p>}
      {list === null && !error && <p className="reel-dim"><span className="reel-spinner" /> Loading projects…</p>}
      {list?.length === 0 && <p className="reel-dim">No projects yet. A new project starts from the videos you choose.</p>}
      <ul>
        {list?.map((p) => {
          const [n, d] = p.rate.split('/');
          return (
            <li key={p.id}>
              <button className="reel-project" onClick={() => onProject(p.id)}>
                <strong>{p.name}</strong>
                <span className="reel-dim">{timecode(p.duration, Number(n) / Number(d ?? 1))}</span>
              </button>
              <Button icon="trash" tip={`Delete ${p.name}`} onClick={() => void remove(p)} />
            </li>
          );
        })}
      </ul>
    </div>
  );
}
