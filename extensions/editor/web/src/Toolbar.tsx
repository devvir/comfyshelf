import { useEffect, useMemo, useRef, useState } from 'react';
import { addMedia, addTrack, addTransition, canSplit, copy, freezable, freeze, join, paste, remove, split, touchingPair } from './state/commands';
import { useEditor, useEditorState } from './state/context';
import { selectedClips } from './state/selectors';
import { Button } from './ui/Button';
import { Progress } from './ui/Progress';
import { TextField } from './ui/TextField';
import { Toggle } from './ui/Toggle';

export function Toolbar({ onProject }: { onProject: (id: string | null) => void }) {
  const e = useEditor();
  const name = useEditorState((s) => s.shown?.name ?? '');
  const undo = useEditorState((s) => s.doc?.undo ?? null);
  const redo = useEditorState((s) => s.doc?.redo ?? null);
  const ripple = useEditorState((s) => s.ripple);
  const snap = useEditorState((s) => s.snap);
  const splittable = useEditorState(() => canSplit(e));
  const frozen = useEditorState(() => freezable(e)?.id ?? null);
  const anything = useEditorState((s) => selectedClips(s).length > 0 || !!s.selection.transition);
  const chosen = useEditorState((s) => selectedClips(s).length > 0);
  const copied = useEditorState((s) => s.copied.length > 0);
  const pair = useEditorState(() => !!touchingPair(e));
  return (
    <header className="reel-toolbar">
      <Button icon="list" tip="All projects" onClick={() => onProject(null)} />
      <TextField label="Project name" value={name} onChange={(to) => e.actions.edit([{ edit: 'rename', to }])} />
      <span className="reel-sep" />
      <Button icon="undo" tip={undo ? `Undo ${undo}` : 'Nothing to undo'} disabled={!undo} onClick={() => e.actions.undo()} />
      <Button icon="redo" tip={redo ? `Redo ${redo}` : 'Nothing to redo'} disabled={!redo} onClick={() => e.actions.redo()} />
      <span className="reel-sep" />
      {e.host.pickMedia && <Button icon="plus" tip="Add media at the playhead" onClick={() => void addMedia(e)}>Add</Button>}
      <TrackMenu />
      <Button icon="split" tip="Split at the playhead (S)" disabled={!splittable} onClick={() => split(e)} />
      <Button icon="freeze" tip="Hold the frame under the playhead for two seconds (F)" disabled={!frozen} onClick={() => freeze(e)} />
      <Button icon="copy" tip="Copy (Ctrl+C)" disabled={!chosen} onClick={() => copy(e)} />
      <Button icon="paste" tip="Paste at the playhead (Ctrl+V)" disabled={!copied} onClick={() => paste(e)} />
      <Button icon="trash" tip="Delete (Del)" disabled={!anything} onClick={() => remove(e)} />
      <Button icon="transition" tip="Transition between the two clips (T)" disabled={!pair} onClick={() => addTransition(e)} />
      <Button icon="join" tip="Join the two parts" disabled={!pair} onClick={() => join(e)} />
      <span className="reel-sep" />
      <Toggle label="Ripple" tip="Trimming or deleting a clip moves what follows on its track, so no gap opens." value={ripple}
        onChange={(v) => e.store.set({ ripple: v })} />
      <Toggle label="Snap" tip="A dragged clip or edge lines up with nearby clip edges and the playhead." value={snap}
        onChange={(v) => e.store.set({ snap: v })} />
      <span className="reel-grow" />
      <ExportButton />
    </header>
  );
}

function TrackMenu() {
  const e = useEditor();
  const [open, setOpen] = useState(false);
  return (
    <span className="reel-menu-anchor">
      <Button tip="Add a track" active={open} onClick={() => setOpen(!open)}>Track</Button>
      {open && (
        <div className="reel-menu" role="menu" onMouseLeave={() => setOpen(false)}>
          <button role="menuitem" onClick={() => { addTrack(e, 'video'); setOpen(false); }}>Video track</button>
          <button role="menuitem" onClick={() => { addTrack(e, 'audio'); setOpen(false); }}>Audio track</button>
        </div>
      )}
    </span>
  );
}

function ExportButton() {
  const e = useEditor();
  const project = useEditorState((s) => s.doc?.project.id);
  const job = useEditorState((s) => Object.values(s.jobs).find((j) => j.kind === 'export' && j.project === project && (j.state === 'waiting' || j.state === 'running')));
  const jobs = useEditorState((s) => s.jobs);
  const finished = useMemo(() => Object.values(jobs).filter((j) => j.kind === 'export' && j.project === project && !['waiting', 'running'].includes(j.state)), [jobs, project]);
  const empty = useEditorState((s) => !s.doc?.duration);
  const [starting, setStarting] = useState(false);
  const told = useRef(new Set<string>());
  useEffect(() => {
    for (const j of finished) {
      if (told.current.has(j.id)) continue;
      told.current.add(j.id);
      if (j.state === 'done') {
        if (e.host.onExported && typeof j.result === 'string') e.host.onExported(j.result);  // a host that says so itself: said once
        else e.actions.say('The video was exported.');
      } else if (j.state === 'failed') {
        e.actions.say(j.error ?? 'The export failed.', 'error');
      }
    }
  }, [e, finished]);
  if (job) {
    return (
      <span className="reel-export">
        <Progress value={job.progress} label="Export" />
        <span>{job.state === 'waiting' ? 'Waiting' : `${Math.round(job.progress * 100)}%`}</span>
        <Button icon="close" tip="Cancel the export" onClick={() => void e.client.cancel(job.id).then((j) => e.actions.track(j))} />
      </span>
    );
  }
  const start = async () => {
    if (!project) return;
    setStarting(true);
    try {
      const j = await e.client.exportVideo(project);
      told.current.delete(j.id);
      e.actions.track(j);
    } catch (err) {
      e.actions.say(err instanceof Error ? err.message : String(err), 'error');
    } finally {
      setStarting(false);
    }
  };
  return <Button icon="export" tone="primary" tip="Render the video to the library" disabled={empty} busy={starting} onClick={() => void start()}>Export</Button>;
}
