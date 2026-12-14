// The side panel's Attributes group: the values set on the image's prompt, then the image's own.
import type { PanelSection } from '../../app/panelSections';
import type { ImageDetail } from '../../api/types';
import { AttributeRows, hasRows } from './Rows';
import { useAttributes } from './api';

function Has({ d, children }: { d: ImageDetail; children: React.ReactNode }) {
  return hasRows(useAttributes() ?? [], d) ? children : <span className="muted">None shown here.</span>;
}

export const sections: PanelSection[] = [{
  id: 'attributes', title: 'Attributes', order: 10,
  View: ({ d }) => <Has d={d}><AttributeRows d={d} onPrompt /><AttributeRows d={d} onPrompt={false} /></Has>,
}];
