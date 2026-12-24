import { useEditorState } from './state/context';

/** One line at the bottom: what the last action could not do, or what it finished. */
export function StatusBar() {
  const message = useEditorState((s) => s.message);
  const sending = useEditorState((s) => s.sending);
  return (
    <footer className="reel-status" aria-live="polite">
      {sending > 0 && <span className="reel-spinner" aria-label="Saving" />}
      {message && <span className={message.tone === 'error' ? 'reel-error' : undefined}>{message.text}</span>}
    </footer>
  );
}
