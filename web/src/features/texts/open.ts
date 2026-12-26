// The texts of a part of the app in a window: opened from wherever they are used, on the one asked for.
import { create } from 'zustand';

export const useTextsWindow = create<{ of: string | null; at?: string; sets?: string[] }>(() => ({ of: null }));
/** of: the part of the app ("movies"). at: the text shown first, as "set/entry". */
export const openTexts = (of: string, at?: string) => useTextsWindow.setState({ of, at });
export const closeTexts = () => useTextsWindow.setState({ of: null });
