// A secret to pass on (a one-time password): hidden until asked for, shown whole in one line of its own, and copied
// whole with a button, so nothing of the text around it comes with it.
import { useState } from 'react';
import { IconButton } from '../atoms';
import { copy } from '../notify';
import s from './Secret.module.css';

export function Secret({ value, what }: { value: string; what: string }) {
  const [seen, setSeen] = useState(false);
  return <div className={s.secret}>
    <output className={s.value} aria-label={what} data-press="own">{seen ? value : '•'.repeat(Math.min(value.length, 12))}</output>
    <IconButton icon={seen ? 'eye-off' : 'eye'} label={seen ? `Hide the ${what.toLowerCase()}` : `Show the ${what.toLowerCase()}`} onClick={() => setSeen(v => !v)} />
    <IconButton icon="copy" label={`Copy the ${what.toLowerCase()}`} onClick={() => copy(value, what)} />
  </div>;
}
