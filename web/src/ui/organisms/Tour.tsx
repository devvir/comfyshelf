// A short tour: one step at a time, each pointing at something on the page (a CSS selector) with a line about it;
// Back, Next, Done. The thing pointed at is ringed; the rest of the page stays as it is.
import { useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { Button } from '../atoms';
import s from './Tour.module.css';

export interface TourStep { target: string; title: string; text: string }

export function Tour({ steps, opened, onClose }: { steps: TourStep[]; opened: boolean; onClose: () => void }) {
  const [i, setI] = useState(0), [box, setBox] = useState<DOMRect | null>(null);
  useEffect(() => { if (opened) setI(0); }, [opened]);
  useEffect(() => {
    if (!opened) return;
    const place = () => setBox(document.querySelector(steps[i]?.target ?? '')?.getBoundingClientRect() ?? null);
    place();
    window.addEventListener('resize', place);
    return () => window.removeEventListener('resize', place);
  }, [opened, i, steps]);
  useEffect(() => {
    if (!opened) return;
    const key = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [opened, onClose]);
  if (!opened || !steps[i]) return null;
  const step = steps[i], last = i === steps.length - 1;
  const left = Math.max(12, Math.min((box?.left ?? 0), window.innerWidth - 340)), top = (box?.bottom ?? 80) + 12;
  return <>
    {box && <div className={s.ring} style={{ left: box.left - 4, top: box.top - 4, width: box.width + 8, height: box.height + 8 }} />}
    <div className={s.card} style={{ left, top }} role="dialog" aria-label={step.title}>
      <b>{step.title}</b>
      <p>{step.text}</p>
      <Group justify="space-between">
        <span className={s.count}>{i + 1} / {steps.length}</span>
        <Group gap={6}>
          {i > 0 ? <Button size="xs" onClick={() => setI(i - 1)}>Back</Button> : <Button size="xs" onClick={onClose}>Skip</Button>}
          <Button size="xs" tone="primary" onClick={() => last ? onClose() : setI(i + 1)}>{last ? 'Done' : 'Next'}</Button>
        </Group>
      </Group>
    </div>
  </>;
}
