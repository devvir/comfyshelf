// The gallery's Add files button: picks files from the device (adding.ts).
import { useRef } from 'react';
import { IconButton } from '../../ui';
import { useLookOnly } from '../access/AccessGate';
import { accepted, addFiles } from './adding';

export function AddFiles() {
  const input = useRef<HTMLInputElement>(null), look = useLookOnly();
  if (look) return null;  // a space only looked at: nothing is added to it
  return <>
    <IconButton icon="plus" label="Add files" tip="Add pictures or videos" onClick={() => input.current?.click()} />
    <input ref={input} type="file" multiple hidden accept={accepted()} aria-label="Files to add"
      onChange={e => { const files = [...(e.target.files ?? [])]; e.target.value = ''; void addFiles(files); }} />
  </>;
}
