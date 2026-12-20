// The Enhance menu's window for a template that works on a file (Extend, Slower...): the settings on the template's
// box, to change before it is queued for the file, or for each file chosen. Open in canvas shows the whole template
// with the file in it. The settings come from the template itself (routes/applying.py).
import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { queryClient } from '../../api/queries';
import { errorText } from '../../api/client';
import type { ApplySetting } from '../../api/types';
import {
  ComfySelect, Dialog, DialogBody, DialogLayout, FormGrid, FormRow, GhostButton, Group, NumberField, QueueFooter, TextArea, TextField, Thumb, Toggle,
} from '../../ui';
import { openApplied } from '../canvas/actions';
import { NeededFiles } from '../manager/NeededFiles';
import { queue, settingsOf, useApply } from './applying';

/** One setting's field, as its widget inside the template is. */
function Field({ s, value, onChange }: { s: ApplySetting; value: unknown; onChange: (v: unknown) => void }) {
  if (s.kind === 'INT' || s.kind === 'FLOAT')  // a random one (a seed): empty is a new value for each job
    return <NumberField kind={s.kind === 'INT' ? 'int' : 'float'} min={s.min ?? undefined} max={s.max ?? undefined} step={s.step ?? undefined}
      value={value as number ?? ''} placeholder={s.random ? 'Random' : undefined} onChange={v => onChange(v === '' ? undefined : v)} aria-label={s.name} />;
  if (s.kind === 'BOOLEAN') return <Toggle checked={!!value} label={s.name} onChange={onChange} />;
  if (s.kind === 'COMBO') return <ComfySelect value={value == null ? null : String(value)} data={(s.options ?? []).map(String)} onChange={onChange} aria-label={s.name} />;
  if (s.multiline) return <TextArea value={String(value ?? '')} minRows={3} maxRows={10} onChange={onChange} aria-label={s.name} />;
  return <TextField value={String(value ?? '')} onChange={onChange} aria-label={s.name} />;
}

export function Apply() {
  const req = useApply(a => a.req), close = () => useApply.setState({ req: null });
  // read each time the window opens (req.opened): a window opened again starts from the template, not from before
  const { data, error } = useQuery({ queryKey: ['apply-settings', req?.path, req?.it.id, req?.opened], enabled: !!req, gcTime: 0,
    queryFn: () => settingsOf(req!) });
  const blocked = !!data?.missing.length;
  // what was changed here; the rest as the template has it (a refresh, after a download, keeps the changes)
  const [edits, setEdits] = useState<Record<string, unknown>>({}), [busy, setBusy] = useState(false), [failed, setFailed] = useState<string | null>(null);
  const [tries, setTries] = useState(1);
  useEffect(() => { setEdits({}); setFailed(null); setTries(1); }, [req]);
  const random = !!data?.settings.some(s => s.random);  // a seed: several tries make different takes
  const valueOf = (s: ApplySetting) => s.name in edits ? edits[s.name] : s.value;
  const n = req?.ids.length ?? 0;
  const send = async (front: boolean) => {
    if (!req || busy) return;
    setBusy(true); setFailed(null);
    const changed = Object.fromEntries(Object.entries(edits).filter(([, v]) => v !== undefined));  // a seed left empty: random
    try { await queue(req, front, changed, tries); close(); }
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
            <Field s={s} value={valueOf(s)} onChange={v => setEdits(x => ({ ...x, [s.name]: v }))} /></FormRow>)}
          {random && <FormRow label="Tries" hint="Each with its own seed">
            <NumberField kind="count" min={1} max={8} value={tries} onChange={v => setTries(typeof v === 'number' ? v : 1)} aria-label="Tries" /></FormRow>}
        </FormGrid>
      </DialogLayout></DialogBody>
      <QueueFooter label={n * tries > 1 ? `Queue ${n * tries}` : 'Queue'} disabled={!data || blocked} busy={busy} onQueue={send} onClose={close}
        status={failed ? <span className="bad">{failed}</span>
          : n > 1 ? <small>The same settings for each video</small>
          : <Group gap={8}>
            <GhostButton size="compact-sm" onClick={() => { close(); void openApplied(req.it.id, req.path, req.artifact); }}>Open in canvas</GhostButton>
            {req.artifact != null && <small>{req.retry ? 'From the video before this extension' : 'From this earlier version'}</small>}
          </Group>} />
    </>}
  </Dialog>;
}
