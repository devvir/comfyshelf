import { useEditorState } from './state/context';
import { Progress } from './ui/Progress';

/** One line at the bottom: preparing still under way, and what the last action could not do, or what it finished. */
export function StatusBar() {
  const message = useEditorState((s) => s.message);
  const sending = useEditorState((s) => s.sending);
  const preparing = useEditorState((s) => {  // the first, so the selector returns a stored object
    const id = s.doc?.project.id;
    return Object.values(s.jobs).find((j) => j.kind === 'prepare' && j.project === id && (j.state === 'waiting' || j.state === 'running')) ?? null;
  });
  return (
    <footer className="reel-status" aria-live="polite">
      {preparing && (
        <span className="reel-preparing" data-tip="Preview unsteady until done">
          {preparing.label}… <Progress value={preparing.progress} label={preparing.label} />
        </span>
      )}
      {sending > 0 && <span className="reel-spinner" aria-label="Saving" />}
      {message && <span className={message.tone === 'error' ? 'reel-error' : undefined}>{message.text}</span>}
    </footer>
  );
}
