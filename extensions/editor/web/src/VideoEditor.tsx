import { type CSSProperties, useEffect, useMemo, useRef } from 'react';
import { Client } from './api/client';
import { DARK, type EditorHost, type EditorTheme } from './host';
import { Inspector } from './inspector/Inspector';
import { ProjectList } from './ProjectList';
import { Actions } from './state/actions';
import { EditorContext, type Editor, useEditorState } from './state/context';
import { keyHandler } from './state/keys';
import { Store } from './state/store';
import { Timeline } from './timeline/Timeline';
import { Toolbar } from './Toolbar';
import { Viewer } from './viewer/Viewer';
import { Sounds } from './Sounds';
import { StatusBar } from './StatusBar';
import { Button } from './ui/Button';
import './editor.css';

export interface VideoEditorProps {
  host: EditorHost;
  /** The project open; none shows the list of projects. The host keeps it (in its address, for Back). */
  project: string | null;
  /** Asked to open another project, or none (back to the list). */
  onProject: (id: string | null) => void;
  /** The open project's name, once it is read and each time it changes. */
  onName?: (name: string) => void;
  theme?: Partial<EditorTheme>;
}

/** The video editor's page. Everything it needs comes in through its props. */
export function VideoEditor({ host, project, onProject, onName, theme }: VideoEditorProps) {
  const editor = useMemo<Editor>(() => {
    const store = new Store();
    const client = new Client(host);
    return { host, client, store, actions: new Actions(store, client) };
  }, [host]);
  const style = useMemo(() => {
    const t = { ...DARK, ...theme };
    return Object.fromEntries(Object.entries(t).map(([k, v]) => [`--reel-${k}`, v])) as CSSProperties;
  }, [theme]);

  useEffect(() => {
    if (!project) return;
    editor.actions.open(project).catch((e) => editor.actions.say(e instanceof Error ? e.message : String(e), 'error'));
  }, [editor, project]);

  const named = useRef(onName);
  named.current = onName;
  useEffect(() => {
    let last = '';
    const tell = () => { const p = editor.store.get().shown; if (p && p.id === project && p.name !== last) named.current?.(last = p.name); };
    tell();
    return editor.store.subscribe(tell);
  }, [editor, project]);

  useEffect(() => {  // the editor's keys, wherever the focus is (keys.ts says which are left alone)
    const onKey = keyHandler(editor);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [editor]);

  useEffect(() => {  // what changes elsewhere: another tab's edits, jobs' progress
    if (typeof EventSource === 'undefined') return;
    const source = new EventSource(editor.client.events());
    source.addEventListener('project', (e) => {
      const data = JSON.parse((e as MessageEvent).data);
      if (data.id === editor.store.get().doc?.project.id && typeof data.revision === 'number') void editor.actions.refresh(data.revision, data.look);
    });
    source.addEventListener('job', (e) => editor.actions.track(JSON.parse((e as MessageEvent).data)));
    return () => source.close();
  }, [editor]);

  return (
    <EditorContext.Provider value={editor}>
      <div className="reel" style={style}>
        {project ? <Workspace onProject={onProject} /> : <ProjectList onProject={onProject} />}
      </div>
    </EditorContext.Provider>
  );
}

function Workspace({ onProject }: { onProject: (id: string | null) => void }) {
  const loaded = useEditorState((s) => !!s.shown);
  const failed = useEditorState((s) => (!s.shown && s.message?.tone === 'error' ? s.message.text : null));
  return (
    <div className="reel-workspace">
      <Toolbar onProject={onProject} />
      <div className="reel-middle">
        <Viewer />
        <Inspector />
      </div>
      <Timeline />
      <StatusBar />
      <Sounds />
      {!loaded && (
        <div className="reel-loading" aria-live="polite">
          {failed ? <>
            <p className="reel-error">{failed === 'Not found.' ? 'This project is not there any more.' : failed}</p>
            <Button icon="list" tip="All projects" onClick={() => onProject(null)}>All projects</Button>
          </> : <span><span className="reel-spinner" /> Opening the project…</span>}
        </div>
      )}
    </div>
  );
}
