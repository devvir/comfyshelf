// The side panel's groups for the file itself: its model, its sampling, how a video was made, the settings its
// workflow offered, what was done to it since, its prompt, its file (once it has one).
import type { PanelSection } from '../../app/panelSections';
import { num } from '../../lib/format';
import { KeyValues } from '../../ui';
import { factsKv, modelKv, samplingKv, videoKv } from './facts';
import { FileHash, PromptOf } from './prompt';

export const sections: PanelSection[] = [
  { id: 'model', title: 'Model', order: 20, aside: d => d.model_alias || d.model, View: ({ d }) => <KeyValues rows={modelKv(d)} /> },
  { id: 'sampling', title: 'Sampling', order: 30, aside: d => [d.steps != null && `${num(d.steps)} steps`, d.cfg != null && `cfg ${num(d.cfg)}`].filter(Boolean).join(' · '), View: ({ d }) => <KeyValues rows={samplingKv(d)} /> },
  { id: 'video', title: 'Video', order: 34, when: d => videoKv(d).length > 0, aside: d => d.fps && d.frame_count ? `${(d.frame_count / d.fps).toFixed(1)} s` : null, View: ({ d }) => <KeyValues rows={videoKv(d)} /> },
  { id: 'settings', title: 'Settings', order: 36, when: d => factsKv(d, 'settings').length > 0, View: ({ d }) => <KeyValues rows={factsKv(d, 'settings')} /> },
  { id: 'applied', title: 'Enhancement', order: 38, when: d => factsKv(d, 'applied').length > 0, aside: d => d.applied_with, View: ({ d }) => <KeyValues rows={factsKv(d, 'applied')} /> },
  { id: 'prompt', title: 'Prompt', order: 40, aside: d => d.prompt_alias || (d.prompt_hash ? '#' + d.prompt_hash.slice(0, 8) : ''), View: PromptOf },
  { id: 'file', title: 'File', order: 70, when: d => !d.making, aside: d => `${d.width}×${d.height}`,
    View: ({ d }) => <KeyValues rows={[['size', `${d.width}×${d.height}, ${(d.size / 1048576).toFixed(1)} MB`], ['file', d.path], ['sha256', <FileHash key="h" sha={d.sha256} />]]} /> },
];
