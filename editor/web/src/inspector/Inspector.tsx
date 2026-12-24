import { findTransition } from '../model';
import { useEditorState } from '../state/context';
import { selectedClips } from '../state/selectors';
import { ClipPanel } from './ClipPanel';
import { ProjectPanel } from './ProjectPanel';
import { TransitionPanel } from './TransitionPanel';

/** The settings of what is selected: a clip, a transition, or (nothing selected) the project. */
export function Inspector() {
  const shown = useEditorState((s) => s.shown);
  const transition = useEditorState((s) => (s.selection.transition && s.shown ? findTransition(s.shown, s.selection.transition)?.transition.id ?? null : null));
  const count = useEditorState((s) => selectedClips(s).length);
  const one = useEditorState((s) => (selectedClips(s).length === 1 ? s.selection.clips.find((id) => s.shown?.tracks.some((t) => t.clips.some((c) => c.id === id))) : null));
  return (
    <aside className="reel-inspector" aria-label="Settings">
      {!shown ? null
        : transition ? <TransitionPanel id={transition} />
        : one ? <ClipPanel id={one} />
        : count > 1 ? <p className="reel-dim">{count} clips selected.</p>
        : <ProjectPanel />}
    </aside>
  );
}
