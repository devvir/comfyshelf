// The Inspect window: checkers look for flaws in one image, the selection, or everything shown, as jobs in the queue.
// It starts as the user's last run left it, else with what Tools > Inspect says (Auto: the best checkers for the
// engine's hardware); everything can be changed here for this run. What was found shows on the images (Checked,
// Flaws) and in the side panel.
import { useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import type { InspectInfo } from '../../api/types';
import { scopeIds, scopes, type Scope } from '../../lib/scope';
import { autoOpenPreview, useSession } from '../../store/session';
import { ui } from '../../store/ui';
import { Check, choose, Dialog, DialogBody, FormRow, Hint, Notice, QueueFooter, ScopePicker, Segmented, toast } from '../../ui';
import { useGalleryPage } from '../gallery/useGallery';
import { noun, plural } from '../../lib/format';
import { useInspect } from './api';
import { Checker, fitOf, type Values } from './Checker';
import s from './Inspect.module.css';

export const RULES: [string, string][] = [['any', 'Any checker flags it'], ['all', 'All checkers flag it']];

/** The engine's hardware, in a few words. */
export const hardwareText = (t: InspectInfo) => t.hardware.kind == null ? 'Engine not answering'
  : t.hardware.kind === 'cpu' ? 'Engine on the processor, no GPU' : `Engine on ${t.hardware.name}, ${t.hardware.gb} GB`;

function Form({ t, it, sel, word, onClose }: { t: InspectInfo; it: number; sel: number[]; word: string; onClose: () => void }) {
  const total = useGalleryPage(p => p.total);
  const options = scopes(sel.length, total, ui().tab === 'gallery', word);
  const [scope, setScope] = useState<Scope>(sel.length ? 'sel' : 'one');
  // the last run's choices, else the defaults (Tools > Inspect)
  const last = t.last, was = (id: string) => last?.checkers[id];
  const [picked, setPicked] = useState(() => Object.fromEntries(t.checkers.map(c => [c.id, last ? !!was(c.id) : c.picked])));
  const [models, setModels] = useState(() => Object.fromEntries(t.checkers.map(c => [c.id, was(c.id)?.model ?? c.model])));
  const [values, setValues] = useState<Record<string, Values>>(() => Object.fromEntries(t.checkers.map(c =>
    [c.id, { ...Object.fromEntries(c.options.map(o => [o.id, o.value])), ...(was(c.id)?.options ?? {}) }])));
  const [rule, setRule] = useState(last?.rule ?? t.rule);
  const [sending, setSending] = useState(false), [error, setError] = useState<string | null>(null);
  const n = options.find(o => o[0] === scope)?.[2] ?? 1;
  const chosen = t.checkers.filter(c => picked[c.id] && fitOf(c, models[c.id]).ok);
  const model = (c: InspectInfo['checkers'][number]) => c.models.find(m => m.id === models[c.id]);
  const lacking = chosen.find(c => model(c)?.installed === false || c.engine_lacks.length);
  const lacks = lacking && model(lacking);
  // what stops a run, in red beside the button
  const why = !t.engine.ok ? 'The engine is not answering.' : !chosen.length ? 'Pick a checker.'
    : !lacking ? null : lacking.engine_lacks.length ? 'The engine needs rebuilding. Run ./shelf up.'
    : lacks?.download?.state === 'downloading' ? `${lacking.label} can run once ${lacks.label} finishes downloading.`
    : `${lacking.label} needs ${lacks?.label ?? 'its model'}. Download it first, or untick ${lacking.label}.`;
  const blocked = !!why;
  const send = async (front: boolean) => {
    if (sending || blocked) return;
    setSending(true); setError(null);
    try {
      const ids = await scopeIds(scope, it, sel);
      const run = (again?: boolean) => ok(client.POST('/api/inspect', { body: { image_ids: ids, rule, front, again,
        checkers: chosen.map(c => ({ id: c.id, model: models[c.id], options: values[c.id] })) } }));
      let r = await run();
      if (r.ask) {  // some checkers looked at some images with other settings: one question for the whole run
        const who = r.ask.checkers.join(', '), old = r.ask.unknown, other = r.ask.images - old;
        const a = await choose({ title: other ? 'Check again with the new settings?' : `Check these ${word}s again?`, action: 'Check again', other: 'Keep results',
          message: (other ? `${who} already checked ${other} of these ${word}s with other settings. ` : '')
            + (old ? `${who} checked ${old} of these ${word}s with an earlier version of ComfyShelf, which did not record the settings used. ` : '')
            + `Checking again replaces those results. Keeping them skips those checks on those ${word}s.` });
        if (!a) return;
        r = await run(a === 'action');
      }
      const skipped = r.exists + r.queued + r.failed + r.checked;
      toast(`${plural(r.sent, word)} queued for Inspect${front ? ' at the top' : ''}.${skipped ? ` ${plural(skipped, word)} skipped.` : ''}`);
      if (r.error) toast(`Queueing stopped: ${r.error}`);
      if (r.sent) { autoOpenPreview(); refresh.queue(); onClose(); }
    } catch (e) { setError(errorText(e)); }
    finally { setSending(false); }
  };
  const status = error ? <span className="bad">{error}</span> : n > 1 ? <small>Checks already done are skipped</small> : '';
  return <>
    <DialogBody>
      {!t.engine.ok && <Notice>{t.engine.error}</Notice>}
      {options.length > 1 && <FormRow full><ScopePicker value={scope} onChange={setScope} options={options} /></FormRow>}
      <Hint mt={8}>{hardwareText(t)}</Hint>
      <div className={s.list}>{t.checkers.map(c => {
        const f = fitOf(c, models[c.id]);
        return <Checker key={c.id} c={c} mayDownload={t.may_download} root={t.root} model={models[c.id]} setModel={v => setModels({ ...models, [c.id]: v })}
          values={values[c.id]} setValue={(k, v) => setValues({ ...values, [c.id]: { ...values[c.id], [k]: v } })}
          head={<Check checked={!!picked[c.id] && f.ok} disabled={!f.ok} aria-label={c.label} onChange={v => setPicked({ ...picked, [c.id]: v })} />} />;
      })}</div>
      {chosen.length > 1 && <div className={s.rule}><FormRow label="Flag when">
        <Segmented size="sm" w="max-content" value={rule} onChange={v => setRule(v as typeof rule)} data={RULES} /></FormRow></div>}
    </DialogBody>
    <QueueFooter label={n > 1 ? `Queue ${n}` : 'Queue'} why={why} busy={sending} onQueue={send} onClose={onClose} status={status} />
  </>;
}

export function Inspect() {
  const req = useSession(x => x.inspect), set = useSession(x => x.set);
  const { data: t } = useInspect(!!req);
  const close = () => set({ inspect: null });
  const sel = req && req.sel.length > 1 && req.sel.some(x => x.id === req.it.id) ? req.sel.map(x => x.id) : [];
  return <Dialog opened={!!req && !!t} onClose={close} size={640} title="Inspect" flush>
    {req && t && <Form key={`${req.it.id}:${sel.join(',')}`} t={t} it={req.it.id} sel={sel} word={noun(sel.length ? req.sel : [req.it])} onClose={close} />}
  </Dialog>;
}
