import { useCallback, useEffect, useRef, useState } from 'react';
import type { Sound } from './api/client';
import { num } from './model';
import { useEditor, useEditorState } from './state/context';
import { Button } from './ui/Button';

const length = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

/** The music and recordings the editor keeps: one is chosen (commands.pickSound), and more are brought from this computer. */
export function Sounds() {
  const e = useEditor();
  const answer = useEditorState((s) => s.pickingSound);
  return answer ? <Picker key="sounds" onPick={(media) => { e.store.set({ pickingSound: null }); answer(media); }} /> : null;
}

function Picker({ onPick }: { onPick: (media: string | null) => void }) {
  const e = useEditor();
  const [list, setList] = useState<Sound[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [coming, setComing] = useState(0);
  const [heard, setHeard] = useState<string | null>(null);
  const box = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const failed = useCallback((err: unknown) => setError(err instanceof Error ? err.message : String(err)), []);
  const read = useCallback(() => e.client.sounds().then(setList, failed), [e, failed]);
  useEffect(() => { void read(); box.current?.focus(); }, [read]);
  const bring = async (files: File[]) => {
    setError(null);
    setComing((n) => n + files.length);
    for (const f of files) {
      await e.client.addSound(f).then((s) => setList((l) => [s, ...(l ?? [])]), failed);
      setComing((n) => n - 1);
    }
  };
  const forget = async (s: Sound) => {
    setError(null);
    if (heard === s.media) setHeard(null);
    setList((l) => l?.filter((x) => x.media !== s.media) ?? null);  // gone at once; back if it cannot be
    await e.client.removeSound(s.media).catch((err) => { failed(err); void read(); });
  };
  return (
    <div className="reel-cover" onPointerDown={(ev) => { if (ev.target === ev.currentTarget) onPick(null); }}>
      <div className="reel-dialog" role="dialog" aria-label="Music and sounds" tabIndex={-1} ref={box}
        onKeyDown={(ev) => { if (ev.key === 'Escape') onPick(null); }}
        onDragOver={(ev) => ev.preventDefault()} onDrop={(ev) => { ev.preventDefault(); void bring([...ev.dataTransfer.files]); }}>
        <header>
          <h3>Music and sounds</h3>
          <Button icon="plus" tone="primary" busy={coming > 0} onClick={() => file.current?.click()}>From this computer…</Button>
          <Button icon="close" tip="Close" onClick={() => onPick(null)} />
          <input ref={file} type="file" accept="audio/*,video/*" multiple hidden aria-label="Sound files" onChange={(ev) => { void bring([...(ev.target.files ?? [])]); ev.target.value = ''; }} />
        </header>
        {error && <p className="reel-error" role="alert">{error}</p>}
        {!list && !error && <p className="reel-dim"><span className="reel-spinner" /> Loading…</p>}
        {list?.length === 0 && <p className="reel-dim">No sounds yet.</p>}
        <ul>{list?.map((s) => (
          <li key={s.media}>
            <Button icon={heard === s.media ? 'pause' : 'play'} tip={heard === s.media ? `Stop ${s.name}` : `Listen to ${s.name}`} onClick={() => setHeard(heard === s.media ? null : s.media)} />
            <button type="button" className="reel-project" onClick={() => onPick(s.media)}><strong>{s.name}</strong><span className="reel-dim">{length(num(s.facts.duration))}</span></button>
            <Button icon="trash" tip={`Delete ${s.name}`} onClick={() => void forget(s)} />
          </li>))}
        </ul>
        {heard && <audio key={heard} src={e.client.soundFile(heard)} autoPlay onEnded={() => setHeard(null)} />}
      </div>
    </div>
  );
}
