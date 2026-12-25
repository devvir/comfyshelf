// The Start tab: where a first visit lands. Make an image from a prompt (no canvas), start from a template,
// look at your images; or skip it all for the canvas. A short tour shows where things are.
import { useEffect, useMemo, useState } from 'react';
import { Group } from '../../ui';
import { useCanvasNodes, useDownloads, useStatus } from '../../api/queries';
import { onEvent, spaced, whileDown } from '../../lib/events';
import { ui } from '../../store/ui';
import { goTool } from '../../app/nav';
import { Button, ComfySelect, EngineNotice, Hint, Notice, ProgressBar, SectionTitle, Segmented, TextArea, toastError, Tour, type TourStep } from '../../ui';
import { canvas } from '../canvas/store';
import { comboOptions, inputSpecs, type NodeDef } from '../canvas/doc';
import { openData, openTemplate } from '../canvas/actions';
import { groupsOf, TemplateCard, useTemplates } from '../canvas/Templates';
import { download } from '../manager/actions';
import { runState, simpleWorkflow, startSimple, type Size } from './simple';
import s from './StartView.module.css';
import { active } from '../downloads/pausing';

// a model to start with when there is none: SDXL base, the one ComfyShelf's Simple image template names
const FIRST = { name: 'sd_xl_base_1.0.safetensors', label: 'SDXL', size: '6.9 GB',
  url: 'https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors' };

const TOUR: TourStep[] = [
  { target: '[data-tab="gallery"]', title: 'Gallery', text: 'Your images and videos, searchable by prompt, model, seed...' },
  { target: '[data-tab="canvas"]', title: 'Canvas', text: "ComfyUI's full workflow editor, when you want it." },
  { target: '[data-tab="queue"]', title: 'Queue', text: "What's running and what's waiting." },
  { target: '[aria-label="New task"]', title: 'New task', text: 'An image or a video, from words or from a file of yours.' },
  { target: '[aria-label="Menu"]', title: 'Menu', text: 'Tools, your library of models and workflows, settings and the documentation.' },
];

const view = (i: { filename: string; subfolder?: string; type?: string }) =>
  `/api/canvas/view?${new URLSearchParams({ filename: i.filename, subfolder: i.subfolder ?? '', type: i.type ?? 'output' })}`;

function NoModel() {
  const { data: dl } = useDownloads();
  const going = dl?.find(d => d.filename === FIRST.name && active(d));
  return <Notice tone="info" title="No model yet">
    {going ? <Group gap="sm">Downloading {FIRST.label}<ProgressBar w={160} value={going.total ? 100 * going.done / going.total : 0} /></Group>
      : <Group gap="sm" mt={4}>
        <Button tone="primary" onClick={() => download(FIRST.url, 'checkpoints', FIRST.name)}>Download SDXL ({FIRST.size})</Button>
        <Button onClick={() => goTool('downloads')}>Find another...</Button>
        <Button onClick={() => goTool('import')}>Import your ComfyUI...</Button>
      </Group>}
  </Notice>;
}

function Create() {
  const { data: nodes, refetch } = useCanvasNodes();
  const { data: dl } = useDownloads();
  const done = dl?.filter(d => d.state === 'done').length ?? 0;
  useEffect(() => { if (done) void refetch(); }, [done, refetch]);  // a model arrived: list it
  const models = useMemo(() => {
    const d = (nodes?.nodes as unknown as Record<string, NodeDef> | undefined)?.CheckpointLoaderSimple;
    const spec = d && new Map(inputSpecs(d)).get('ckpt_name');
    return spec ? comboOptions(spec).map(String) : [];
  }, [nodes]);
  const [prompt, setPrompt] = useState(''), [model, setModel] = useState<string | null>(null), [size, setSize] = useState<Size>('square');
  const [pid, setPid] = useState<string | null>(null), [state, setState] = useState<Awaited<ReturnType<typeof runState>> | null>(null);
  const [made, setMade] = useState<unknown>(null);
  const use = model && models.includes(model) ? model : models[0];
  useEffect(() => {  // the job, read as it moves on (job.progress, once a second at most) and when it ends
    if (!pid) return;
    let over = false;
    const read = async () => {
      if (over) return;
      const r = await runState(pid).catch(() => null);
      if (r) setState(r);
      if (r?.finished) over = true;
    };
    const moving = spaced(read, 1000);
    const stop = onEvent(['job.progress', 'job.started', 'job.ended', 'stream.back'], e => {
      if (e.name === 'stream.back' || e.data.id === pid) { if (e.name === 'job.progress') moving(); else void read(); }
    });
    const asked = whileDown(() => void read(), 1000);
    void read();
    return () => { over = true; stop(); asked(); };
  }, [pid]);
  const create = async () => {
    try {
      const wf = await simpleWorkflow({ prompt, model: use!, size });
      setMade(wf); setState(null); setPid(await startSimple(wf));
    } catch (e) { toastError(e); }
  };
  const busy = !!pid && !state?.finished;
  const image = Object.values(state?.outputs ?? {}).flatMap(o => (o as { images?: { filename: string }[] }).images ?? [])[0];
  return <section className={s.create}>
    <TextArea aria-label="Prompt" placeholder="Describe the image" minRows={3} maxRows={8} value={prompt} onChange={setPrompt} data-autofocus
      onKeyDown={e => { if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && prompt.trim() && use && !busy) void create(); }} />
    {!models.length && nodes ? <NoModel /> : <Group gap="sm">
      <ComfySelect w={320} data={models} value={use ?? null} onChange={setModel} aria-label="Model" />
      <Segmented<Size> data={[['square', 'Square'], ['portrait', 'Portrait'], ['landscape', 'Landscape']]} value={size} onChange={setSize} />
      <Button tone="primary" disabled={!prompt.trim() || !use || busy} onClick={create}>Create</Button>
    </Group>}
    {busy && <Group gap="sm"><ProgressBar w={240} value={state?.progress ? 100 * state.progress.value / state.progress.max : 0} animated={!state?.progress} />
      <Hint>{state?.progress ? `step ${state.progress.value} of ${state.progress.max}` : 'starting'}</Hint></Group>}
    {state?.error && <Notice>{state.error.message}</Notice>}
    {image && <img className={s.result} src={view(image)} alt={prompt} />}
    {!!made && <Group gap="sm">
      {image && <Button onClick={() => ui().set({ tab: 'gallery' })}>To the gallery</Button>}
      <Button onClick={() => openData(made)}>How it's generated</Button>
    </Group>}
  </section>;
}

function StartTemplates() {
  const { data } = useTemplates(true);
  const picks = useMemo(() => groupsOf(data).flatMap(g => g.items).filter(t => t.openSource !== false && (t.mediaType ?? 'image') === 'image'
    && !t.requiresCustomNodes?.length).sort((a, b) => (b.usage ?? 0) - (a.usage ?? 0)).slice(0, 8), [data]);
  if (!picks.length) return null;
  return <section>
    <SectionTitle apart extra={<Button size="xs" onClick={() => { ui().set({ tab: 'canvas' }); canvas().set({ templates: true }); }}>All templates...</Button>}>
      Start from a template</SectionTitle>
    <div className={s.templates}>{picks.map(t => <TemplateCard key={t.path} t={t} onPick={x => void openTemplate(x.path, x.title)} />)}</div>
  </section>;
}

export function StartView() {
  const { data: st } = useStatus();
  const [tour, setTour] = useState(false);
  return <div className={s.page}>
    <Group justify="space-between" align="flex-end">
      <h1 className={s.title}>What will you generate?</h1>
      <Group gap="sm">
        <Button onClick={() => setTour(true)}>Show me around</Button>
        <Button onClick={() => ui().set({ tab: 'canvas' })}>Open the canvas</Button>
      </Group>
    </Group>
    <EngineNotice conn={st} />
    <Create />
    <StartTemplates />
    <Tour steps={TOUR} opened={tour} onClose={() => setTour(false)} />
  </div>;
}
