// Text that the browser owns while it is typed in: its own undo (word by word), selection and cursor. The one text
// field of every window and of the canvas's nodes.
import { memo, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { weigh } from '../../lib/attention';
import { TextArea, TextField } from '../atoms';

/** The caller is told each change; a change from elsewhere (undo on the canvas, a new value) is shown when the field is
 * not in use. The field has no starting text through React (React rewrites a text area's starting text after every
 * key, and the browser then undoes key by key instead of word by word): it is set once, directly. weighs: Ctrl+Up and
 * Ctrl+Down weigh the selection, or the word at the cursor, more or less, as ComfyUI's prompts do. */
export function TextOf({ name, value, multiline, placeholder, onChange, className, weighs = false, minRows = 3, maxRows = 14 }: {
  name: string; value: unknown; multiline?: boolean; placeholder?: string; onChange: (v: string) => void; className?: string; weighs?: boolean;
  minRows?: number; maxRows?: number }) {
  const ref = useRef<HTMLInputElement & HTMLTextAreaElement>(null), text = String(value ?? '');
  const tell = useRef(onChange);
  tell.current = onChange;
  const send = useCallback((v: string) => tell.current(v), []);
  useEffect(() => { const el = ref.current; if (el && document.activeElement !== el && el.value !== text) el.value = text; }, [text]);
  const [first] = useState(text);
  useLayoutEffect(() => { if (ref.current) ref.current.value = first; }, [first]);  // set here, not as defaultValue: React rewrites that after every key
  return <Field fieldRef={ref} name={name} multiline={!!multiline} placeholder={placeholder} onChange={send} className={className} weighs={weighs}
    minRows={minRows} maxRows={maxRows} />;
}

const Field = memo(function Field({ fieldRef, name, multiline, placeholder, onChange, className, weighs, minRows, maxRows }: {
  fieldRef: React.RefObject<HTMLInputElement & HTMLTextAreaElement | null>; name: string; multiline: boolean; placeholder?: string; onChange: (v: string) => void;
  className?: string; weighs: boolean; minRows: number; maxRows: number }) {
  return multiline
    ? <TextArea ref={fieldRef} className={`${className ?? ''} nowheel`} size="xs" aria-label={name} autosize minRows={minRows} maxRows={maxRows} placeholder={placeholder}
        onChange={onChange}
        onKeyDown={weighs ? e => {  // Ctrl+Up / Ctrl+Down: the selection (or the word at the cursor) weighs more or less, as one step to undo
          if (!(e.ctrlKey || e.metaKey) || (e.key !== 'ArrowUp' && e.key !== 'ArrowDown')) return;
          e.preventDefault();
          const el = e.currentTarget, w = weigh(el.value, el.selectionStart, el.selectionEnd, e.key === 'ArrowUp');
          if (w.text === el.value) return;
          let from = 0; while (from < el.value.length && el.value[from] === w.text[from]) from++;
          let end = 0; while (end < el.value.length - from && el.value[el.value.length - 1 - end] === w.text[w.text.length - 1 - end]) end++;
          el.setSelectionRange(from, el.value.length - end);
          document.execCommand('insertText', false, w.text.slice(from, w.text.length - end));  // as typed: the field's own undo takes it
          el.setSelectionRange(w.start, w.end);
        } : undefined} />
    : <TextField ref={fieldRef} className={className} size="xs" aria-label={name} placeholder={placeholder} onChange={onChange} />;
});
