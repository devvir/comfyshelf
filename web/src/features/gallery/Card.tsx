// One image in the gallery: the picture (its own aspect), stars (yours, else predicted, outlined), and its settings.
import { memo, useEffect, useRef, useState } from 'react';
import type { Card as CardT } from '../../api/types';
import { num, stars } from '../../lib/format';
import { onCards, shownIn } from '../attributes/api';
import { textOf } from '../attributes/ui';
import { useSession } from '../../store/session';
import { useLiveFrame } from '../preview/LivePreview';
import { AliasText } from '../../ui';
import s from './Card.module.css';

/** Where the image is: its own collection when it has one (marked, as in the side panel), else its prompt's name. */
export const PromptTag = ({ it }: { it: CardT }) => it.own_collection && it.collection
  ? <span className="alias" title="Image override"><AliasText alias={it.collection} /> *</span>
  : it.prompt_alias ? <AliasText alias={it.prompt_alias} className="alias" /> : <span className="hash">#{(it.prompt_hash || '').slice(0, 8)}</span>;

/** The image being made: its job's latest frame, marked In progress. */
function Making({ id }: { id: string }) {
  const frame = useLiveFrame(id);  // the gallery lists the card once there is one (useGallery)
  return <>{frame ? <img src={frame} alt="" draggable={false} data-ok /> : <div className={s.blank} />}<span className={s.making}>In progress</span></>;
}

/** tag: what sets this card apart in its stack (its Z value), shown on the picture. */
export const Card = memo(function Card({ it, i, current, picked, tag }: { it: CardT; i: number; current: boolean; picked: boolean; tag?: string }) {
  const [loaded, setLoaded] = useState(false);
  const gone = useSession(x => x.stale.has(it.id));  // changed out of the filters: stays, dimmed, until the next refresh
  const first = useSession(x => i === 0 && x.current == null);  // no current card yet: Tab reaches the first one
  const el = useRef<HTMLDivElement>(null);
  useEffect(() => {  // the keyboard's focus follows the current card while it is among the cards
    if (current && el.current && el.current !== document.activeElement && document.activeElement?.closest('[data-i]')) el.current.focus({ preventScroll: true });
  }, [current]);
  const loras = it.loras.map(l => l.alias || l.name).join('+');
  const extra = onCards().filter(a => it.attrs?.[a.id]).map(a => `${a.label}: ${textOf(a, it.attrs![a.id].value)}`).join(' · ');
  return (
    <div ref={el} className={s.card} role="option" aria-selected={picked} tabIndex={current || first ? 0 : -1}
      aria-label={`Image ${it.prompt_alias || '#' + (it.prompt_hash || '').slice(0, 8)}, ${it.model_alias || it.model || 'no metadata'}, seed ${num(it.seed)}`}
      data-i={i} data-making={it.making || undefined} data-current={current || undefined} data-picked={picked || undefined} data-gone={gone || undefined} draggable
      style={it.width && it.height ? { '--ar': `${it.width}/${it.height}` } as React.CSSProperties : undefined}>
      {it.making ? <Making id={it.making} /> : <img loading="lazy" src={it.thumb} alt="" draggable={false} data-ok={loaded || undefined} onLoad={() => setLoaded(true)} onError={() => setLoaded(true)} />}
      {shownIn('stars', 'card') && <span className={s.stars} data-auto={!it.stars || undefined}>{stars(it.stars || it.auto)}</span>}
      {tag && <span className={s.tag}>{tag}</span>}
      {gone && <span className={s.gone}>Filtered out</span>}
      {(it.auto_state === 'queued' || it.auto_state === 'passed') && <span className={s.autoTag} title="Auto enhance">{it.auto_state === 'queued' ? 'enhanced' : 'would pass'}</span>}
      <div className={s.cap}>
        {it.has_meta ? <>
          <div className={s.p}><PromptTag it={it} /> · {it.model_alias || it.model}{loras ? ' | ' + loras : ''}</div>
          S={num(it.steps)} Z={num(it.seed)} CFG={num(it.cfg)}<br />{it.sampler} | {it.scheduler}
        </> : <><div className="bad">{it.parse_error || 'no metadata'}</div>{it.path}</>}
        {extra && <div className={s.attrs}>{extra}</div>}
      </div>
    </div>
  );
});
