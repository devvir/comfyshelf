// Several lines that grow with their text: prompts (in the code font).
// The growing is done here, on the field itself. Mantine's autosize copies the text into a hidden second field on
// every key, and the browser then undoes key by key instead of word by word. For the same reason React does not
// control the text (it rewrites a text area's starting text on every render): the value given is written to the
// field only when it differs from what the field holds, as when it is changed from elsewhere.
import { useCallback, useEffect, useLayoutEffect, useRef, type Ref } from 'react';
import { Textarea, type TextareaProps } from '@mantine/core';
import s from './atoms.module.css';

type Props = Omit<TextareaProps, 'onChange' | 'autosize'> & { onChange: (v: string) => void; autosize?: boolean; ref?: Ref<HTMLTextAreaElement> };

export function TextArea({ onChange, autosize = true, minRows = 1, maxRows, ref, onInput, value, ...p }: Props) {
  const own = useRef<HTMLTextAreaElement | null>(null);
  const fit = useCallback(() => {
    const el = own.current;
    if (!el || !autosize) return;
    const cs = getComputedStyle(el), line = parseFloat(cs.lineHeight) || 1.4 * parseFloat(cs.fontSize);
    const edge = parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth), pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
    el.style.height = 'auto';
    const most = maxRows ? maxRows * line + pad + edge : Infinity, h = Math.min(most, Math.max(minRows * line + pad + edge, el.scrollHeight + edge));
    el.style.height = `${h}px`;
    el.style.overflowY = el.scrollHeight + edge > h + 1 ? 'auto' : 'hidden';
  }, [autosize, minRows, maxRows]);
  useLayoutEffect(() => {
    const el = own.current;
    if (el && value != null && el.value !== String(value)) el.value = String(value);
    fit();
  });
  useEffect(() => {  // narrower or wider (a divider dragged, a panel opened), its lines break elsewhere: as tall as they are now
    const el = own.current;
    if (!el || !autosize || typeof ResizeObserver === 'undefined') return;
    let width = el.offsetWidth;
    const seen = new ResizeObserver(() => { if (el.offsetWidth !== width) { width = el.offsetWidth; fit(); } });
    seen.observe(el);
    return () => seen.disconnect();
  }, [autosize, fit]);
  const setRef = useCallback((el: HTMLTextAreaElement | null) => {
    own.current = el;
    if (typeof ref === 'function') ref(el); else if (ref) (ref as { current: HTMLTextAreaElement | null }).current = el;
  }, [ref]);
  return <Textarea spellCheck={false} classNames={{ input: s.mono }} rows={minRows} {...p} autosize={false} ref={setRef}
    onInput={e => { fit(); onInput?.(e); }} onChange={e => onChange(e.currentTarget.value)} />;
}
