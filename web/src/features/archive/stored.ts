// Which of a window's chosen model files only the archive or backup folder has: the job loads them from there,
// more slowly (TaskNotices says so). Read from the one archive state the server keeps.
import { useArchive } from '../../api/queries';
import { baseName } from '../../lib/format';

export function useStoredOnly(files: (string | null | undefined)[]): string[] {
  const { data: a } = useArchive();
  if (!a?.configured) return [];
  const only = new Set(a.archived.filter(x => !x.on_disk).map(x => baseName(x.rel)));
  return [...new Set(files.filter((f): f is string => !!f).map(f => baseName(f.replace(/\\/g, '/'))))].filter(f => only.has(f));
}
