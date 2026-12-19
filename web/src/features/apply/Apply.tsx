// The Enhance menu's window for a template that works on a file (Extend, Slower...): the settings on the template's
// box, to change before it is queued for the file, or for each file chosen. Open in canvas shows the whole template
// with the file in it. The settings come from the template itself (routes/applying.py).
import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { queryClient } from '../../api/queries';
import { errorText } from '../../api/client';
import type { ApplySetting } from '../../api/types';
import {
  ComfySelect, Dialog, DialogBody, DialogLayout, FormGrid, FormRow, GhostButton, NumberField, QueueFooter, TextArea, TextField, Thumb, Toggle,
} from '../../ui';
import { openApplied } from '../canvas/actions';
import { NeededFiles } from '../manager/NeededFiles';
import { queue, settingsOf, useApply } from './applying';

/** One setting's field, as its widget inside the template is. */
function Field({ s, value, onChange }: { s: ApplySetting; value: unknown; onChange: (v: unknown) => void }) {
  if (s.kind === 'INT' || s.kind === 'FLOAT')
    return <NumberField kind={s.kind === 'INT' ? 'int' : 'float'} min={s.min ?? undefined} max={s.max ?? undefined} step={s.step ?? undefined}
      value={value as number} onChange={onChange} aria-label={s.name} />;
  if (s.kind === 'BOOLEAN') return <Toggle checked={!!value} label={s.name} onChange={onChange} />;
  if (s.kind === 'COMBO') return <ComfySelect value={value == null ? null : String(value)} data={(s.options ?? []).map(String)} onChange={onChange} aria-label={s.name} />;
  if (s.multiline) return <TextArea value={String(value ?? '')} minRows={3} maxRows={10} onChange={onChange} aria-label={s.name} />;
  return <TextField value={String(value ?? '')} onChange={onChange} aria-label={s.name} />;
}

export function Apply() {
  const req = useApply(a => a.req), close = () => useApply.setState({ req: null });
  const { data, error } = useQuery({ queryKey: ['apply-settings', req?.path, req?.it.id], enabled: !!req, queryFn: () => settingsOf(req!.path, req!.it.id) });
  const blocked = !!data?.missing.length;
  const [values, setValues] = useState<Record<string, unknown>>({}), [busy, setBusy] = useState(false), [failed, setFailed] = useState<string | null>(null);
  useEffect(() => { setValues(Object.fromEntries((data?.settings ?? []).map(s => [s.name, s.value]))); setFailed(null); }, [data]);
  const n = req?.ids.length ?? 0;
  const send = async (front: boolean) => {
    if (!req || busy) return;
    setBusy(true); setFailed(null);
    const changed = Object.fromEntries(Object.entries(values).filter(([k, v]) => data?.settings.find(s => s.name === k)?.value !== v));
    try { await queue(req.path, req.menu, req.ids, front, changed); close(); }
    catch (e) { setFailed(errorText(e)); }
    finally { setBusy(false); }
  };
  return <Dialog opened={!!req} onClose={close} size={620} title={data?.title || req?.menu || ''} flush>
    {req && <>
      <DialogBody><DialogLayout aside={<Thumb src={req.it.thumb} />}>
        <FormGrid>
          {error && <FormRow full><span className="bad">{errorText(error)}</span></FormRow>}
          {blocked && <FormRow full><NeededFiles items={data.missing} blocking changed={() => void queryClient.invalidateQueries({ queryKey: ['apply-settings'] })} /></FormRow>}
          {data && !data.settings.length && <FormRow full>This template has no settings to change.</FormRow>}
          {data?.settings.map(s => <FormRow key={s.name} label={s.name}>
            <Field s={s} value={values[s.name]} onChange={v => setValues(x => ({ ...x, [s.name]: v }))} /></FormRow>)}
        </FormGrid>
      </DialogLayout></DialogBody>
      <QueueFooter label={n > 1 ? `Queue ${n}` : 'Queue'} disabled={!data || blocked} busy={busy} onQueue={send} onClose={close}
        status={failed ? <span className="bad">{failed}</span>
          : n > 1 ? <small>The same settings for each video</small>
          : <GhostButton size="compact-sm" onClick={() => { close(); void openApplied(req.it.id, req.path); }}>Open in canvas</GhostButton>} />
    </>}
  </Dialog>;
}
