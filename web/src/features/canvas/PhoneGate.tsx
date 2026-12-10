// The canvas on a phone: a workflow's nodes and wires need a large screen, so the tab says so and offers the
// canvas as it is to whoever wants it anyway (once, for the session).
import { useState } from 'react';
import { Button, usePhone } from '../../ui';
import s from './Canvas.module.css';

export function PhoneGate({ children }: { children: React.ReactNode }) {
  const phone = usePhone();
  const [anyway, setAnyway] = useState(false);
  if (!phone || anyway) return children;
  return <div className={s.gate}>
    <h2>The canvas needs a large screen</h2>
    <p>A workflow is a page of nodes and wires. Editing one takes a mouse or a trackpad and room to see it.</p>
    <p>The gallery, the queue and New task work on a phone. Open ComfyShelf on a computer for the canvas.</p>
    <Button onClick={() => setAnyway(true)}>Open the canvas anyway</Button>
  </div>;
}
