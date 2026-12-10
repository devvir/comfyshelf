import type { ToolDef } from '../../app/tools';
import { ComfyUIView, DownloadsView, ImportView, PacksView } from './ManagerView';

const group = 'Engine';
export const tools: ToolDef[] = [
  { id: 'packs', label: 'Node packs', group, order: 100, View: PacksView, search: 'node packs' },
  { id: 'downloads', label: 'Model downloads', group, order: 110, View: DownloadsView, search: 'downloads' },
  { id: 'comfyui', label: 'ComfyUI', group, order: 120, View: ComfyUIView },
  { id: 'import', label: 'Import', group, order: 130, View: ImportView },
];
