// The side panel's Attributes group: the file's name, the values set on the image's prompt, then the image's own.
import type { PanelSection } from '../../app/panelSections';
import { KeyValues } from '../../ui';
import { Name } from './Name';
import { AttributeRows } from './Rows';

export const sections: PanelSection[] = [{
  id: 'attributes', title: 'Attributes', order: 10,
  View: ({ d }) => <><KeyValues rows={[['name', <Name key="n" d={d} />]]} /><AttributeRows d={d} onPrompt /><AttributeRows d={d} onPrompt={false} /></>,
}];
