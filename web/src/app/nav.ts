// Going somewhere in the app: a tab, or a tool of the Tools or Library page (each its own tab).
import { ui } from '../store/ui';
import { toolOf } from './tools';

export const goTab = (tab: string) => ui().set({ tab });
export const goTool = (tool: string) => ui().set({ tab: toolOf(tool).page, tool });
