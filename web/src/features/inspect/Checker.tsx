// One checker, as the Inspect window and Tools > Inspect show it: what it finds, whether it runs here (and why not,
// and what is lost without it), its model (downloaded or not), and its options. The control at its head is the
// caller's: a tick in the window, Auto / Always / Never in Tools.
import { useState } from 'react';
import type { InspectChecker, InspectOption } from '../../api/types';
import { Button, Collapsible, GhostButton, Dropdown, FormGrid, FormRow, Hint, NumberField, ProgressBar, TextArea, Toggle, toastError } from '../../ui';
import { download, gb, install } from './api';
import s from './Inspect.module.css';

export type Values = Record<string, unknown>;

/** The checker with this model: whether it runs here, why not, slowly. */
export function fitOf(c: InspectChecker, model: string | null) {
  const m = c.models.find(x => x.id === model);
  return m ? { ok: m.ok, slow: m.slow, why: m.why, m } : { ok: c.ok, slow: c.slow, why: c.why, m: undefined };
}

/** Its model: Download, its progress, or who may download it. */
function Get({ c, model, mayDownload }: { c: InspectChecker; model: string; mayDownload: boolean }) {
  const m = c.models.find(x => x.id === model);
  const [asking, setAsking] = useState(false);
  if (!m || m.installed) return null;
  const d = m.download;
  if (d?.state === 'downloading') return <div className={s.get}>
    <ProgressBar value={d.total ? (100 * d.done) / d.total : 0} aria-label={`Downloading ${m.label}`} />
    <Hint>{gb(d.done)} of {gb(d.total)}</Hint></div>;
  return <div className={s.get}>
    <Hint tone={d?.state === 'failed' ? 'error' : undefined}>{d?.state === 'failed' ? `The download of ${m.label} failed. ${d.error ?? ''}` : `Needs ${m.label}, ${gb(m.size)}.`}</Hint>
    {mayDownload ? <Button size="compact-sm" loading={asking} onClick={async () => {
      setAsking(true);
      try { await download(c, m.id); } catch (e) { toastError(e); } finally { setAsking(false); }
    }}>{d?.state === 'failed' ? 'Retry' : 'Download'}</Button> : <Hint>Root can download it.</Hint>}
  </div>;
}

/** A checker in a container of its own: Install (root), its progress, or why it failed. */
function Install({ c, root }: { c: InspectChecker; root: boolean }) {
  const [asking, setAsking] = useState(false);
  const st = c.install;
  if (!st) return null;
  const go = async (on: boolean) => { setAsking(true); try { await install(c, on); } catch (e) { toastError(e); } finally { setAsking(false); } };
  if (st.state === 'on') return root ? <div className={s.get}><Hint>Installed.</Hint>
    <GhostButton loading={asking} onClick={() => go(false)}>Turn off</GhostButton></div> : null;
  if (st.state === 'installing') return <div className={s.get}><ProgressBar value={100} animated striped aria-label={`Installing ${c.label}`} /><Hint>Building</Hint></div>;
  return <div className={s.get}>
    <Hint tone={st.state === 'failed' ? 'error' : undefined}>{st.state === 'failed' ? st.error : 'Built here from its authors\' repository.'}</Hint>
    {root ? <Button size="compact-sm" loading={asking} onClick={() => go(true)}>{st.state === 'failed' ? 'Retry' : 'Install'}</Button> : <Hint>Root can install it.</Hint>}
  </div>;
}

function Field({ o, value, set }: { o: InspectOption; value: unknown; set: (v: unknown) => void }) {
  if (o.kind === 'toggle') return <Toggle checked={!!value} label={o.label} onChange={set} />;
  if (o.kind === 'choice') return <Dropdown value={String(value ?? '')} onChange={set} aria-label={o.label}
    data={o.choices.map(x => ({ value: x.value, label: x.label }))} />;
  if (o.kind === 'text') return <TextArea value={String(value ?? '')} onChange={set} minRows={3} maxRows={12} aria-label={o.label} />;
  const whole = Number.isInteger(o.step ?? 1);
  return <NumberField kind={whole ? 'int' : 'float'} value={value as number} min={o.min ?? undefined} max={o.max ?? undefined}
    step={o.step ?? undefined} onChange={v => set(v === '' ? o.default : Number(v))} aria-label={o.label} />;
}

export function Checker({ c, head, model, setModel, values, setValue, mayDownload, root }: {
  c: InspectChecker; head: React.ReactNode; model: string | null; setModel: (v: string) => void;
  values: Values; setValue: (id: string, v: unknown) => void; mayDownload: boolean; root: boolean }) {
  const [open, setOpen] = useState(false);
  const f = fitOf(c, model);
  const runs = c.models.some(m => m.ok) || (!c.models.length && c.ok);
  return <div className={s.checker} data-off={!f.ok || undefined} data-checker={c.id}>
    <div className={s.head}>{head}<span className={s.name}>{c.label}</span><span className={s.finds}>{c.finds}</span></div>
    {!f.ok && <Hint>{f.why} {c.lost}</Hint>}
    {f.ok && f.slow && <Hint>{f.why}</Hint>}
    <Install c={c} root={root} />
    {c.engine_lacks.length > 0 && <Hint tone="error">The engine is older than ComfyShelf. Run ./shelf up to rebuild it.</Hint>}
    {runs && <>
      {c.models.length > 1 && <FormGrid><FormRow label="Model">
        <Dropdown value={model} onChange={setModel} aria-label={`${c.label} model`}
          data={c.models.map(m => ({ value: m.id, label: m.ok ? m.label : `${m.label} · does not fit` }))} /></FormRow></FormGrid>}
      {model && f.ok && <Get c={c} model={model} mayDownload={mayDownload} />}
      {c.options.length > 0 && <Collapsible title="Options" open={open} onToggle={() => setOpen(!open)}>
        <FormGrid>{c.options.map(o => <FormRow key={o.id} label={o.label} tip={o.tip || undefined} hint={o.hint || undefined}>
          <Field o={o} value={values[o.id]} set={v => setValue(o.id, v)} /></FormRow>)}</FormGrid>
      </Collapsible>}
    </>}
  </div>;
}
