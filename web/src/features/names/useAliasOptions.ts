// Aliases to pick from while naming: every alias, and each category's start ("outdoors/") to type a new one in it.
import { useMemo } from 'react';
import { useFacets } from '../../api/queries';
import { filterQuery, useUi } from '../../store/ui';

export function useAliasOptions(): string[] {
  const u = useUi();
  const aliases = useFacets(filterQuery(u)).data?.aliases;
  return useMemo(() => {
    const all = aliases || [];
    const cats = [...new Set(all.filter(a => a.includes('/')).map(a => a.split('/')[0] + '/'))];
    return [...new Set([...cats, ...all])];
  }, [aliases]);
}
