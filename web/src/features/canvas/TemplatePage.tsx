// A template's page in the Templates window: what it is for and what it needs, before anything is put on the canvas.
// What it says comes from the template's index entry (title, purpose, description, memory, size) and from the
// workflow file itself (stages, model files, node types): read with the engine's node list, the same rule as the
// Missing bar (modelsOf), so the page and the canvas never disagree about what is here.
import { useMemo } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useCanvasNodes } from '../../api/queries';
import { useBackCloses } from '../../lib/back';
import { Button, Code, GhostButton, Hint, Icon, Link, SectionTitle, Table, Tag } from '../../ui';
import type { NodeDef, Workflow } from './doc';
import { modelsOf } from './Missing';
import type { TemplateItem } from './Templates';
import s from './Canvas.module.css';

const gb = (n: number) => n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : `${Math.max(1, Math.round(n / 1e6))} MB`;

/** The workflow's stages: its own list, else its groups from left to right. */
const stagesOf = (t: TemplateItem, wf?: Workflow) => t.stages?.length ? t.stages
  : [...(wf?.groups ?? [])].sort((a, b) => (a.bounding?.[0] ?? 0) - (b.bounding?.[0] ?? 0)).map(g => g.title).filter((x): x is string => !!x);

export function TemplatePage({ t, file, onOpen, onBack }: { t: TemplateItem; file: string; onOpen: () => void; onBack: () => void }) {
  useBackCloses(true, onBack);
  const { data: wf, error } = useQuery({ queryKey: ['template-file', t.path], staleTime: 600_000,
    queryFn: async () => { const r = await fetch(file); if (!r.ok) throw new Error('The template file could not be read.'); return await r.json() as Workflow; } });
  const { data: nodes } = useCanvasNodes();
  const need = useMemo(() => wf && nodes ? modelsOf(wf, nodes.nodes as unknown as Record<string, NodeDef>, nodes.widgets) : null, [wf, nodes]);
  const stages = stagesOf(t, wf);
  const missing = need?.files.filter(f => !f.here).length ?? 0;
  return <section className={s.templatePage} aria-label="Template">
    <div className={s.templateHead}>
      <GhostButton size="xs" onClick={onBack}><Icon name="prev" size={14} /> All templates</GhostButton>
      <Button tone="primary" data-autofocus onClick={onOpen}>Open</Button>
    </div>
    <div className={s.templateMain}>
      {t.pic ? <img src={t.pic} alt="" /> : <div className={s.noThumb} />}
      <div>
        <h2>{t.title || t.name}</h2>
        {t.purpose && <p className={s.purpose}>{t.purpose}</p>}
        {t.description && <p>{t.description}</p>}
        <span className={s.templateTags}>
          {t.tags?.map(x => <Tag key={x} tone="info">{x}</Tag>)}
          {t.openSource === false && <Tag tone="warn" title="Runs on a paid API">API</Tag>}
        </span>
        <dl className={s.facts}>
          {t.vram != null && <><dt>Video memory</dt><dd>about {t.vram} GB</dd></>}
          {!!t.size && <><dt>Download</dt><dd>{gb(t.size)}</dd></>}
          {!!t.models?.length && <><dt>Models</dt><dd>{t.models.join(', ')}</dd></>}
          {!!t.artifacts?.length && <><dt>Keeps</dt><dd>{t.artifacts.join(', ')}</dd></>}
          {t.tutorialUrl && <><dt>Guide</dt><dd><Link href={t.tutorialUrl}>{new URL(t.tutorialUrl).hostname}</Link></dd></>}
        </dl>
      </div>
    </div>
    {stages.length > 0 && <>
      <SectionTitle>Stages</SectionTitle>
      <ol className={s.stages}>{stages.map((x, i) => <li key={i}>{x}</li>)}</ol>
    </>}
    <SectionTitle>Model files</SectionTitle>
    {error ? <Hint tone="error">{String((error as Error).message)}</Hint> : !need ? <Hint>Reading the template...</Hint>
      : !need.files.length ? <Hint>None</Hint>
      : <Table stacked><tbody>{need.files.map(f => <tr key={f.value}>
          <td data-row style={{ overflowWrap: 'anywhere' }}><Code>{f.value.split('/').pop()}</Code></td>
          <td><Hint>{f.folder ?? f.node}</Hint></td>
          <td>{f.here ? <Tag tone="info">Here</Tag> : <Tag tone="warn">Missing</Tag>}</td>
          <td>{!f.here && f.url && <Link href={f.url} size="xs">Link</Link>}</td>
        </tr>)}</tbody></Table>}
    {missing > 0 && <Hint mt="xs">Open offers the missing models for download.</Hint>}
    {!!need?.types.length && <>
      <SectionTitle>Nodes not installed</SectionTitle>
      <Hint>{need.types.join(', ')}</Hint>
    </>}
  </section>;
}
