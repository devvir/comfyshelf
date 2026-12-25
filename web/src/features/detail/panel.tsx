// The side panel's groups every image has: its model, its sampling, its prompt, its file (once it has one).
import type { PanelSection } from '../../app/panelSections';
import { num } from '../../lib/format';
import { KeyValues } from '../../ui';
import { modelKv, samplingKv } from './facts';
import { FileHash, PromptOf } from './prompt';

export const sections: PanelSection[] = [
  { id: 'model', title: 'Model', order: 20, aside: d => d.model_alias || d.model, View: ({ d }) => <KeyValues rows={modelKv(d)} /> },
  { id: 'sampling', title: 'Sampling', order: 30, aside: d => `${num(d.steps)} steps · cfg ${num(d.cfg)}`, View: ({ d }) => <KeyValues rows={samplingKv(d)} /> },
  { id: 'prompt', title: 'Prompt', order: 40, aside: d => d.prompt_alias || (d.prompt_hash ? '#' + d.prompt_hash.slice(0, 8) : ''), View: PromptOf },
  { id: 'file', title: 'File', order: 70, when: d => !d.making, aside: d => `${d.width}×${d.height}`,
    View: ({ d }) => <KeyValues rows={[['size', `${d.width}×${d.height}, ${(d.size / 1048576).toFixed(1)} MB`], ['file', d.path], ['sha256', <FileHash key="h" sha={d.sha256} />]]} /> },
];
