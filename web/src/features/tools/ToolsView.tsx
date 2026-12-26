// The Tools and Library pages: a sidebar of their tools (app/tools.ts), and the open one. One search for the page
// narrows the open tool's list (a tool without a list has nothing to search).
import { toolGroups, toolOf, tools, type ToolPage } from '../../app/tools';
import { goTool } from '../../app/nav';
import { useUi } from '../../store/ui';
import { ErrorBoundary, NavLayout, TextField } from '../../ui';

export function ToolsView({ page }: { page: ToolPage }) {
  const every = tools.use(), picked = toolOf(useUi(u => u.tool));
  const tool = picked.page === page ? picked : every.find(t => t.page === page)!;  // the page's first, for one of the other page
  const groups = toolGroups(page).map(g => ({ title: g.group, items: g.tools.map(t => ({ key: t.id, label: t.label, extra: t.Alert && <t.Alert /> })) }));
  const q = useUi(u => u.toolq), set = useUi(u => u.set);
  const search = <TextField size="xs" type="search" data-find={page} aria-label={`Search ${page}`} value={q} onChange={v => set({ toolq: v })}
    placeholder={tool.search ? `Search ${tool.search}` : 'Nothing to search here'} disabled={!tool.search} />;
  return <NavLayout groups={groups} value={tool.id} onChange={goTool} top={search}>
    <ErrorBoundary key={tool.id} name={tool.label}><tool.View /></ErrorBoundary>
  </NavLayout>;
}
