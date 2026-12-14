// The side panel's Similar group: how many images look like this one, by each measure (as close as the settings
// say). A click opens them.
import type { PanelSection } from '../../app/panelSections';
import { showSimilar, useNear } from './similar';
import s from './Similar.module.css';

function Near({ id }: { id: number }) {
  const { data } = useNear(id);
  if (!data) return <span className="muted">Counting…</span>;
  return <div className={s.near}>{data.map(m =>
    <button key={m.id} disabled={!m.count} title={m.count == null ? 'Nothing to compare yet' : undefined} onClick={() => showSimilar(id, m.id)}>
      {m.label} <b>{m.count ?? '–'}</b>
    </button>)}</div>;
}

export const sections: PanelSection[] = [{
  id: 'similar', title: 'Similar', order: 50,
  View: ({ d }) => <Near id={d.id} />,
}];
