import { useToolSearch, type ToolDef } from '../../app/tools';
import { TabView, Text } from '../../ui';
import { TextsEditor } from './TextsEditor';

function Instructions() {
  return <TabView tools={<Text size="sm" c="dimmed">What language and video models are told</Text>} flush>
    <div style={{ height: '100%', padding: '12px 18px', boxSizing: 'border-box', overflow: 'auto' }}><TextsEditor search={useToolSearch()} /></div></TabView>;
}
export const tools: ToolDef[] = [{ id: 'instructions', label: 'Instructions', page: 'tools', group: 'Engine', order: 125, View: Instructions, search: 'texts' }];
