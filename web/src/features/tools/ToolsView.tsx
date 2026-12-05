// The Tools tab: your library (models, workflows, prompts) and the engine (node packs, downloads, ComfyUI, import),
// a sidebar of the tools found in app/tools.ts.
import { toolGroups, toolOf } from '../../app/tools';
import { goTool } from '../../app/nav';
import { useUi } from '../../store/ui';
import { ErrorBoundary, NavLayout } from '../../ui';

export function ToolsView() {
  const tool = toolOf(useUi(u => u.tool));
  const groups = toolGroups().map(g => ({ title: g.group, items: g.tools.map(t => ({ key: t.id, label: t.label, extra: t.Alert && <t.Alert /> })) }));
  return <NavLayout groups={groups} value={tool.id} onChange={goTool}>
    <ErrorBoundary key={tool.id} name={tool.label}><tool.View /></ErrorBoundary>
  </NavLayout>;
}
