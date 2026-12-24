// The side panel's Inspection group: what the checkers found in the image.
import type { PanelSection } from '../../app/panelSections';
import { Found } from './Found';

export const sections: PanelSection[] = [{
  id: 'inspection', title: 'Inspection', order: 60,
  when: d => !!d.inspections?.length,
  // the checkers' verdict in a word or two, beside the closed group
  aside: d => d.inspections!.some(r => r.verdict === 'flagged') ? 'flagged' : d.inspections!.some(r => r.verdict === 'clean') ? 'clean' : d.inspections!.some(r => r.verdict === 'failed') ? 'could not look' : 'not looked at',
  View: ({ d }) => <Found found={d.inspections!} />,
}];
