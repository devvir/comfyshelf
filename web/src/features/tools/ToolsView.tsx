// The Tools tab: your library (models, workflows, prompts) and the engine (node packs, downloads, ComfyUI, import),
// a sidebar of the tools found in app/tools.ts.
import { toolGroups, toolOf } from '../../app/tools';
import { goTool } from '../../app/nav';
import { useUi } from '../../store/ui';
import { ErrorBoundary, NavLayout, TextField } from '../../ui';

export function ToolsView() {
  const tool = toolOf(useUi(u => u.tool));
  const groups = toolGroups().map(g => ({ title: g.group, items: g.tools.map(t => ({ key: t.id, label: t.label, extra: t.Alert && <t.Alert /> })) }));
  const q = useUi(u => u.toolq), set = useUi(u => u.set);
  // one search for the tab: it narrows the open tool's list (a tool without a list has nothing to search)
  const search = <TextField size="xs" type="search" data-find="tools" aria-label="Search tools" value={q} onChange={v => set({ toolq: v })}
    placeholder={tool.search ? `Search ${tool.search}` : 'Nothing to search here'} disabled={!tool.search} />;
  return <NavLayout groups={groups} value={tool.id} onChange={goTool} top={search}>
    <ErrorBoundary key={tool.id} name={tool.label}><tool.View /></ErrorBoundary>
  </NavLayout>;
}
