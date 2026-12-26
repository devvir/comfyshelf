// What the canvas's controls do: open (a saved workflow, an image's, a file), save, save as, download, run
// and follow the run node by node, stop.
import { K } from '../../api/keys';
import { ApiError, client, ok } from '../../api/client';
import { canvasNodes, queryClient, refresh } from '../../api/queries';
import { ask, askText, choose, toast, toastError, working } from '../../ui';
import { ui } from '../../store/ui';
import { afterRun, empty, type NodeDef, type Workflow } from './doc';
import { needs } from './Missing';
import { readWorkflowFile } from './png';
import { instancesAfterRun } from './subgraph';
import { canvas, closeTab, commit, openInTab, switchTab, useCanvas } from './store';

/** A workflow opened in a new tab of the canvas (an empty, untouched tab is used instead), and the canvas shown. */
function show(wf: Workflow, name: string | null) {
  openInTab(wf, name);
  ui().set({ tab: 'canvas' });
}

/** A workflow from elsewhere (a picture at a site) opened in a new tab. */
export const showWorkflow = (wf: unknown) => show(wf as Workflow, null);

const tryOpen = async (load: () => Promise<unknown>, name: string | null) => {
  const done = working('Opening the workflow');
  try { const wf = await load() as Workflow; done(); show(wf, name); return true; } catch (e) { done(); toastError(e); return false; }
};

/** A tab closed. One with unsaved changes asks first, as ComfyUI: save it, close it anyway, or keep it open. */
export async function close(id: number) {
  const s = canvas();
  const t = id === s.id ? s : s.others.find(x => x.id === id);
  if (t?.dirty) {
    const name = t.name?.replace(/\.json$/, '') || 'Untitled';
    const a = await choose({ title: 'Save changes?', message: `${name} has unsaved changes. Closing without saving loses these changes.`,
      action: 'Save', other: 'Close without saving' });
    if (!a) return;
    if (a === 'action') {
      switchTab(id);
      await save();
      if (canvas().dirty) return;  // not saved (cancelled, or it failed): the tab stays
    }
  }
  closeTab(id);
}

export const openNew = () => tryOpen(async () => empty(), null);
export const openSaved = (path: string) => tryOpen(() => ok(client.GET('/api/canvas/workflow', { params: { query: { path } } })), path);
export const openImage = (iid: number) => tryOpen(() => ok(client.GET('/api/canvas/image/{iid}', { params: { path: { iid } } })), null);
/** An image's inpaint workflow (Enhance > Inpaint): the image loaded for a mask, its prompt and model; run from the canvas. */
export const openInpaint = (iid: number) => tryOpen(() => ok(client.GET('/api/canvas/inpaint/{iid}', { params: { path: { iid } } })), null);
/** What a gallery card of an image being made carries when dragged: its job's id. */
export const JOB_DRAG = 'application/x-comfyshelf-job';
/** A queued, running or finished job's workflow (its layout when the canvas queued it), followed as a run of the
 *  canvas's own is: the node at work outlined, the sampler's preview, what each node made. */
export const openJob = async (pid: string) => {
  const opened = await tryOpen(async () => {
    const r = await fetch(`/api/queue/${pid}/workflow/job.json`);
    if (!r.ok) throw new Error('That job is no longer in the queue.');
    return ok(client.POST('/api/canvas/open', { body: { data: await r.json() } }));
  }, null);
  if (!opened) return;
  canvas().set({ run: { pid, state: null } });
  void follow([pid]);
};
/** A template that works on a picture or video, on the canvas with that file in it; what it needs that's missing
 *  offered at once, as for any template. others: the rest of the pictures, for a template that takes several. */
export const openApplied = async (iid: number, path: string, artifact?: number, others: number[] = []) => {
  await tryOpen(() => ok(client.GET('/api/apply/{iid}', { params: { path: { iid }, query: { path, artifact, others: others.join() } } })), null);
  canvas().set({ needs: canvas().needs + 1 });
};
/** A template on the canvas; what it needs that's missing (models, nodes) offered at once. */
/** whole: one that takes several pictures, with a loader for each it can take, to be changed and saved. */
export const openTemplate = async (path: string, { whole = false }: { whole?: boolean } = {}) => {
  await tryOpen(async () => {
    const r = await fetch(`/api/canvas/template?${new URLSearchParams({ path, ...(whole && { whole: 'true' }) })}`);
    if (!r.ok) throw new Error(`no template ${path}`);
    return ok(client.POST('/api/canvas/open', { body: { data: await r.json() } }));
  }, null);
  canvas().set({ needs: canvas().needs + 1 });
};

/** The workflow kept as one of your templates (the Templates window lists it). */
export async function saveAsTemplate() {
  const name = await askText({ title: 'Save as a template', action: 'Save', input: { label: 'Name', value: canvas().name?.replace(/\.json$/, '') || '' } });
  if (!name) return;
  try {
    await ok(client.POST('/api/canvas/templates', { body: { name, workflow: canvas().wf as unknown as Record<string, never> } }));
    queryClient.invalidateQueries({ queryKey: ['templates'] });
    toast(`Template ${name} saved. Open it from Templates > Yours.`);
  } catch (e) { toastError(e); }
}
/** A workflow (as files have it) on the canvas. */
export const openData = (data: unknown) => tryOpen(async () => ok(client.POST('/api/canvas/open', { body: { data: data as Record<string, never> } })), null);
export const openFile = (f: File) => tryOpen(async () => ok(client.POST('/api/canvas/open', { body: { data: await readWorkflowFile(f) } })), null);

/** Pick a file (a workflow's JSON, or a PNG that carries one) and open it. */
export function pickFile() {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = '.json,application/json,.png,image/png';
  input.onchange = () => { const f = input.files?.[0]; if (f) void openFile(f); };
  input.click();
}

async function saveTo(path: string) {
  try {
    await ok(client.PUT('/api/canvas/workflow', { body: { path, workflow: canvas().wf as unknown as Record<string, unknown> } }));
    const name = path.endsWith('.json') ? path : path + '.json';
    canvas().set({ name, dirty: false });
    refresh.savedWorkflows();
    toast(`Saved ${name.replace(/\.json$/, '')}`);
  } catch (e) { toastError(e); }
}

export async function saveAs() {
  // a workflow has a name; that it is kept as a .json file is not the user's concern
  const bare = (n: string) => n.replace(/\.json$/i, '');
  const typed = await askText({ title: 'Save workflow as', action: 'Save', input: { label: 'Name', value: bare(canvas().name || 'Untitled') } });
  if (!typed) return;
  const path = bare(typed.trim()) + '.json';
  const exists = (await queryClient.fetchQuery({ queryKey: [K.canvasWorkflows], queryFn: () => ok(client.GET('/api/canvas/workflows')) }).catch((): string[] => []))
    .includes(path);
  if (exists && path !== canvas().name && !await ask({ title: 'Replace the workflow?', message: `A workflow named ${bare(path)} exists. Saving replaces that workflow.`, action: 'Replace', danger: true })) return;
  await saveTo(path);
}

export const save = () => { const n = canvas().name; return n ? saveTo(n) : saveAs(); };

const bare = (n: string) => n.replace(/\.json$/i, '');

/** The shown workflow renamed where it is saved (a "/" puts it in a folder); one never saved is saved instead. */
export async function rename() {
  const from = canvas().name;
  if (!from) return saveAs();
  const typed = await askText({ title: 'Rename workflow', action: 'Rename', input: { label: 'Name', value: bare(from) } });
  if (!typed || bare(typed.trim()) === bare(from)) return;
  try {
    await ok(client.POST('/api/canvas/workflow/move', { body: { path: from, to: typed.trim() } }));
    canvas().set({ name: bare(typed.trim()) + '.json' });
    refresh.savedWorkflows();
  } catch (e) { toastError(e); }
}

/** The shown workflow's saved file deleted; the tab keeps the workflow, unsaved. */
export async function deleteSaved() {
  const name = canvas().name;
  if (!name || !await ask({ title: 'Delete the workflow?', message: `The saved workflow ${bare(name)} will be deleted.`, action: 'Delete', danger: true })) return;
  try {
    await ok(client.DELETE('/api/canvas/workflow', { params: { query: { path: name } } }));
    canvas().set({ name: null, dirty: true });
    refresh.savedWorkflows();
  } catch (e) { toastError(e); }
}

/** The shown workflow in a new tab, unsaved. */
export const duplicateTab = () => openInTab(JSON.parse(JSON.stringify(canvas().wf)), null);

/** Every node and group taken off the shown workflow (undo brings them back). */
export const clearWorkflow = () => commit({ ...canvas().wf, nodes: [], links: [], groups: [] } as Workflow);

/** Several tabs closed, one after the other (each with unsaved changes asks). */
export async function closeTabs(ids: number[]) { for (const id of ids) await close(id); }

export function download() {
  const { wf, name } = canvas();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(wf, null, 2)], { type: 'application/json' }));
  a.download = (name?.split('/').pop() || 'workflow.json');
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

// ---------------------------------------------------------------- running
const polling = new Map<number, number>();  // per tab: its newest follower (an older one stops)

/** A batch followed node by node, one run after the other (pids grows while the batch is still being queued):
 * the node at work, its progress, the sampler's preview, and what each node made. */
async function follow(pids: string[]) {
  const tab = canvas().id, me = (polling.get(tab) ?? 0) + 1;
  polling.set(tab, me);
  const mine = () => polling.get(tab) === me && canvas().order.includes(tab);
  const away = async () => { while (mine() && canvas().id !== tab) await new Promise(r => setTimeout(r, 500)); };  // another tab shown: waits, and goes on when this one is back
  for (let i = 0; i < pids.length; i++) {
    const pid = pids[i];
    await away();
    if (i > 0) { if (!mine()) return; canvas().set({ run: { pid, state: null, at: i + 1, of: pids.length } }); }
    for (;;) {
      await away();
      if (!mine() || canvas().run?.pid !== pid) return;
      try {
        const state = await ok(client.GET('/api/canvas/run/{prompt_id}', { params: { path: { prompt_id: pid } } }));
        if (canvas().id !== tab) continue;  // switched away meanwhile: shown when back
        if (canvas().run?.pid !== pid) return;
        canvas().set({ run: { ...canvas().run!, pid, state, at: i + 1, of: Math.max(pids.length, canvas().count) } });
        if (state.finished) {
          if (state.error) { toastError(new Error(state.error.message || 'The run failed')); return; }
          break;
        }
      } catch (e) { toastError(e); return; }
      await new Promise(r => setTimeout(r, 500));
    }
  }
}

/** The workflow queued count times (canvas().count), "control after generate" moving values on after each, as
 * the page does (a new seed each time); each run followed node by node as its turn comes. */
export async function run(front = false, outputs?: string[]) {
  let last: string | null = null;  // a batch keeps its order, wherever it goes in the queue
  const pids: string[] = [];
  try {
    const { nodes, widgets } = await canvasNodes();
    const lack = needs(canvas().wf, nodes as unknown as Record<string, NodeDef>, widgets);
    if (lack.types.length || lack.files.length) {  // it cannot run yet: what it lacks is offered, with Download and Install
      canvas().set({ needs: canvas().needs + 1 });
      return;
    }
    for (let i = 0; i < Math.max(1, canvas().count); i++) {
      const sent = canvas().wf;
      const started: { prompt_id: string; unused?: string[] } = await ok(client.POST('/api/canvas/run', { body: { workflow: sent as unknown as Record<string, unknown>, front, after: last, outputs } }));
      const { prompt_id, unused } = started;
      if (i === 0 && unused?.length) toast(unused.length === 1 ? `${unused[0]} is not connected to an output. The job runs without this node.`
        : `${unused.length} nodes are not connected to an output. The job runs without these nodes.`);
      last = prompt_id; pids.push(prompt_id);
      const s = canvas(), next = instancesAfterRun(afterRun(s.wf, nodes as unknown as Record<string, NodeDef>, widgets), nodes as unknown as Record<string, NodeDef>, widgets);
      s.set({ wf: next, dirty: s.dirty || next !== s.wf && JSON.stringify(next) !== JSON.stringify(s.wf), ...(i === 0 && { run: { pid: prompt_id, state: null } }) });
      if (i === 0) void follow(pids);
    }
  } catch (e) { toastError(e); }
}

/** The run followed here, cancelled: taken out of the queue while it waits, stopped while it runs. */
export async function stop() {
  const pid = canvas().run?.pid;
  if (pid) try { await ok(client.POST('/api/queue/cancel', { body: { ids: [pid] } })); } catch (e) { toastError(e); }
}

export const running = () => { const r = useCanvas.getState().run; return !!r && !r.state?.finished; };

// ---------------------------------------------------------------- files for nodes that load one (LoadImage...)
export async function uploadFile(f: File): Promise<string> {
  const r = await fetch(`/api/canvas/upload?${new URLSearchParams({ name: f.name })}`, { method: 'POST', body: f, headers: { 'content-type': f.type || 'application/octet-stream' } });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new ApiError(typeof body.detail === 'string' ? body.detail : `${r.status} ${r.statusText}`, r.status);
  return body.name as string;
}

export function pickUpload(then: (f: File) => void, accept = 'image/*') {
  const input = document.createElement('input');
  input.type = 'file';
  input.accept = accept;
  input.onchange = () => { const f = input.files?.[0]; if (f) then(f); };
  input.click();
}
