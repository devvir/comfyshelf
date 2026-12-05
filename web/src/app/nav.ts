// Going somewhere in the app: a tab, or one of the Tools tab's tools.
import { ui } from '../store/ui';

export const goTab = (tab: string) => ui().set({ tab });
export const goTool = (tool: string) => ui().set({ tab: 'tools', tool });
