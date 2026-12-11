// Tools > Inspect: what each checker is used for by default (Auto: when it is among the best for the engine's
// hardware), its model and options, the rule that combines them, and the downloads. Root also sets whether slow
// checkers may run. The Inspect window starts from these.
import { useState } from 'react';
import { matches, useToolSearch } from '../../app/tools';
import type { InspectChecker } from '../../api/types';
import { Dropdown, FormGrid, FormRow, Hint, Notice, Segmented, TabView, Text, toastError, useDebouncedCallback } from '../../ui';
import { PrefsGroup } from '../settings/Settings';
import { saveDefaults, useInspect } from './api';
import { Checker, type Values } from './Checker';
import { RULES, hardwareText } from './Inspect';

const save = (body: Parameters<typeof saveDefaults>[0]) => saveDefaults(body).catch(toastError);

function Row({ c, mayDownload, root }: { c: InspectChecker; mayDownload: boolean; root: boolean }) {
  const [values, setValues] = useState<Values>(() => Object.fromEntries(c.options.map(o => [o.id, o.value])));
  const later = useDebouncedCallback((v: Values) => save({ checkers: { [c.id]: { options: v } } }), 600);
  const use = <Dropdown size="xs" value={c.use} aria-label={`${c.label} by default`} w={150}
    onChange={v => save({ checkers: { [c.id]: { use: v } } })}
    data={[{ value: 'auto', label: `Auto: ${c.picked && c.use === 'auto' ? 'on' : c.use === 'auto' ? 'off' : 'best here'}` }, { value: 'on', label: 'Always' }, { value: 'off', label: 'Never' }]} />;
  return <Checker c={c} mayDownload={mayDownload} root={root} model={c.model} setModel={v => save({ checkers: { [c.id]: { model: v } } })}
    values={values} setValue={(k, v) => { const next = { ...values, [k]: v }; setValues(next); later(next); }}
    head={c.unavailable ? null : use} />;
}

export function InspectTool() {
  const { data: t, error } = useInspect();
  const q = useToolSearch();
  const shown = t?.checkers.filter(c => matches(q, c.label, c.finds)) ?? [];
  return <TabView tools={<Hint>{t ? hardwareText(t) : ''}</Hint>}>
    {error && <Notice>{String((error as Error).message)}</Notice>}
    {t && !shown.length && <Text c="dimmed">No checker matches the search.</Text>}
    {shown.map(c => <Row key={c.id} c={c} mayDownload={t!.may_download} root={t!.root} />)}
    {t && <FormGrid><FormRow label="Flag when" hint="with several checkers">
      <Segmented size="sm" w="max-content" value={t.rule} onChange={v => save({ rule: v })} data={RULES} /></FormRow></FormGrid>}
    {t?.root && <PrefsGroup group="Inspect" />}
  </TabView>;
}
