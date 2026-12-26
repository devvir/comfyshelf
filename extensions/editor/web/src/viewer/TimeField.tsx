import { useState } from 'react';
import { frameOf, timecode } from '../model';
import { seek } from '../state/commands';
import { useEditor, useEditorState } from '../state/context';
import { rateOf } from '../state/selectors';

/** Where the playhead is, and a field to type where it should go: "12" seconds, "1:05", or with frames, "1:05.12". */
export function TimeField() {
  const e = useEditor();
  const rate = useEditorState((s) => rateOf(s.shown));
  const playhead = useEditorState((s) => s.playhead);
  const [typed, setTyped] = useState<string | null>(null);
  const go = () => {
    const to = typed == null ? null : frameOf(typed, rate);
    if (to != null) { e.store.set({ playing: false }); seek(e, to); }
    setTyped(null);
  };
  return (
    <span data-tip="Go to a time">
      <input className="reel-at" aria-label="Go to a time" value={typed ?? timecode(playhead, rate)} onFocus={(ev) => { setTyped(timecode(playhead, rate)); ev.target.select(); }}
        onChange={(ev) => setTyped(ev.target.value)} onBlur={go} onKeyDown={(ev) => { if (ev.key === 'Enter') ev.currentTarget.blur(); if (ev.key === 'Escape') { setTyped(null); const el = ev.currentTarget; setTimeout(() => el.blur()); } }} />
    </span>
  );
}
