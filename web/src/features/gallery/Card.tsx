// One image in the gallery: the picture (its own aspect), stars (yours, else predicted, outlined), and its settings.
import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { Card as CardT } from '../../api/types';
import { clockDur, num, stars, kindOf } from '../../lib/format';
import { titleOf } from '../../lib/kinds';
import { onCards, useOnCards } from '../attributes/api';
import { textOf } from '../attributes/ui';
import { useStandsFor } from '../../app/imageMenu';
import { useSession } from '../../store/session';
import { useIsRunning } from '../../api/queries';
import { useFrame } from '../preview/frames';
import { AliasText, Icon } from '../../ui';
import { sizeMade } from '../../lib/compare';
import s from './Card.module.css';

/** Where the image is: its own collection when it has one (marked, as in the side panel), else its prompt's name. */
export const PromptTag = ({ it }: { it: CardT }) => it.own_collection && it.collection
  ? <span className="alias" title="Override"><AliasText alias={it.collection} /> *</span>
  : it.prompt_alias ? <AliasText alias={it.prompt_alias} className="alias" /> : <span className="hash">#{(it.prompt_hash || '').slice(0, 8)}</span>;

/** A job waiting in line: its image's place, marked Queued. */
const Queued = () => <><div className={s.queued}><Icon name="queued" size={28} /></div><span className={s.making} data-queued>Queued</span></>;

/** The image being made: its job's latest frame, marked In progress. */
function Making({ id }: { id: string }) {
  const frame = useFrame(id);
  return <>{frame ? <img src={frame} alt="" draggable={false} data-ok /> : <div className={s.blank} />}<span className={s.making}>In progress</span></>;
}

const labelOf = (it: CardT) => `${titleOf(it.path)} ${it.prompt_alias || '#' + (it.prompt_hash || '').slice(0, 8)}, ${it.model_alias || it.model || 'no metadata'}, seed ${num(it.seed)}`;
const ratio = (it: CardT) => it.width && it.height ? { '--ar': `${it.width}/${it.height}` } as React.CSSProperties : undefined;

/** A card far from view (ui/Near): its place and size only, as light as can be. Named and numbered as the card is,
 * so the arrows, a range picked with Shift and the selection count it where it is. */
export const CardShell = ({ it, i, picked }: { it: CardT; i: number; picked: boolean }) =>
  <div className={s.shell} data-i={i} data-picked={picked || undefined} aria-label={labelOf(it)} style={ratio(it)}><div /></div>;

/** The caption's height as drawn (the cards far from view are that much taller than their pictures): read from a card
 * once, and again when what the captions show changes. */
let capFor: string | null = null;
function useCaptionHeight(el: React.RefObject<HTMLDivElement | null>, shown: string) {
  useLayoutEffect(() => {
    if (capFor === shown) return;
    const cap = el.current?.querySelector<HTMLElement>(`.${s.cap}`);
    if (!cap) return;
    capFor = shown;
    document.documentElement.style.setProperty('--cs-cap', `${cap.offsetHeight}px`);
  }, [el, shown]);
}

/** tag: what sets this card apart in its stack (its Z value), shown on the picture. */
export const Card = memo(function Card({ it, i, current, picked, tag }: { it: CardT; i: number; current: boolean; picked: boolean; tag?: string }) {
  const [loaded, setLoaded] = useState(false);
  const gone = useSession(x => x.stale.has(it.id));  // changed out of the filters: stays, dimmed, until the next refresh
  const running = useIsRunning(it.making), stands = useStandsFor(it);
  const first = useSession(x => i === 0 && x.current == null);  // no current card yet: Tab reaches the first one
  const el = useRef<HTMLDivElement>(null);
  // a job's card: In progress while its job is the one running, as the status says now (not as the list said when it was read)
  const waiting = !!it.making && !running;
  useEffect(() => {  // the keyboard's focus follows the current card while it is among the cards
    if (current && el.current && el.current !== document.activeElement && document.activeElement?.closest('[data-i]')) el.current.focus({ preventScroll: true });
  }, [current]);
  // the caption: each value the user shows on cards (Settings > Attributes), in the caption's own places
  const shown = useOnCards(), on = (id: string) => (',' + shown + ',').includes(',' + id + ','), strength = on('lora_strength');
  const loras = on('lora') || strength ? it.loras.map(l => `${l.alias || l.name}${strength && l.strength != null ? ' ' + num(l.strength) : ''}`).join('+') : '';
  const head = on('model') && (it.model_alias || it.model) || '';  // (the LoRAs have a line of their own: beside the model they were cut off)
  const line = [on('steps') && `S=${num(it.steps)}`, on('seed') && `Z=${num(it.seed)}`, on('cfg') && `CFG=${num(it.cfg)}`, on('dims') && sizeMade(it)].filter(Boolean).join(' ');
  const how = [on('sampler') && it.sampler, on('scheduler') && it.scheduler].filter(Boolean).join(' | ');
  useCaptionHeight(el, shown);
  const extra = onCards().filter(a => it.attrs?.[a.id]).map(a => `${a.label}: ${textOf(a, it.attrs![a.id].value)}`).join(' · ');
  return (
    <div ref={el} className={s.card} role="option" aria-selected={picked} tabIndex={current || first ? 0 : -1}
      aria-label={labelOf(it)}
      data-i={i} data-making={it.making || undefined} data-queued={waiting || undefined} data-trashed={it.trashed ? true : undefined} data-current={current || undefined} data-picked={picked || undefined} data-gone={gone || undefined} draggable
      style={ratio(it)}>
      {it.making ? waiting ? <Queued /> : <Making id={it.making} /> : <img loading="lazy" src={it.thumb} alt="" draggable={false} data-ok={loaded || undefined} onLoad={() => setLoaded(true)} onError={() => setLoaded(true)} />}
      {stands ? <span className={s.stands} title={stands.label} data-stands><Icon name={stands.icon} size={20} /></span>
        : !it.making && kindOf(it.path).mark && <span className={s.video} aria-label={titleOf(it.path)}>{kindOf(it.path).mark}</span>}
      {/* the top left corner, one under the other: a video's length, the stars, the sort's value */}
      <div className={s.corner}>
        {!it.making && it.duration != null && <span className={s.length} aria-label="Length">{clockDur(it.duration)}</span>}
        {on('stars') && <span className={s.stars} data-auto={!it.stars || undefined}>{stars(it.stars || it.auto)}</span>}
        {tag && <span className={s.tag}>{tag}</span>}
      </div>
      {gone && <span className={s.gone}>Filtered out</span>}
      {(it.auto_state === 'queued' || it.auto_state === 'passed') && <span className={s.autoTag} title="Auto enhance">{it.auto_state === 'queued' ? 'enhanced' : 'would pass'}</span>}
      <div className={s.cap}>
        {it.has_meta ? <>
          {(on('prompt') || head) && <div className={s.p}>{on('prompt') && <PromptTag it={it} />}{on('prompt') && head ? ' · ' : ''}{head}</div>}
          {loras && <div className={s.p} title={loras} data-loras>{loras}</div>}
          {line}{line && how ? <br /> : null}{how}
        </> : it.parse_error ? <><div className="bad">{it.parse_error}</div>{it.path}</>
          : it.collection ? <div className={s.p}><AliasText alias={it.collection} className="alias" /></div>  /* a picture of one's own, in its collection */
          : <><div className="muted">No metadata</div>{it.path}</>}
        {extra && <div className={s.attrs}>{extra}</div>}
        <button type="button" className={s.select} title={picked ? 'Remove from selection' : 'Add to selection'} tabIndex={-1} data-select><Icon name="select" size={14} /> {picked ? 'Selected' : 'Select'}</button>
      </div>
    </div>
  );
});
