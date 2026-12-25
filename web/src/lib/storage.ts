// The browser's storage for what the page remembers (the persisted stores), written calmly: a store that
// changes many times a second (a resizer dragged, a workflow running) is saved once things settle, and a full or
// forbidden storage (private mode, a very large workflow) never breaks the change itself.
import type { StateStorage } from 'zustand/middleware';

/** where: the storage, asked for when it is used (a browser may refuse it). */
export function calmStorage(ms = 300, where: () => Storage = () => localStorage): StateStorage {
  const waiting = new Map<string, string>();
  let t: ReturnType<typeof setTimeout> | undefined;
  const flush = () => {
    clearTimeout(t); t = undefined;
    for (const [k, v] of waiting) { try { where().setItem(k, v); } catch { /* full, or not allowed: kept for this visit only */ } }
    waiting.clear();
  };
  if (typeof window !== 'undefined') {
    window.addEventListener('pagehide', flush);
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flush(); });
  }
  return {
    getItem: k => { if (waiting.has(k)) return waiting.get(k)!; try { return where().getItem(k); } catch { return null; } },
    setItem: (k, v) => { waiting.set(k, v); t ??= setTimeout(flush, ms); },
    removeItem: k => { waiting.delete(k); try { where().removeItem(k); } catch { /* nothing to remove */ } },
  };
}
