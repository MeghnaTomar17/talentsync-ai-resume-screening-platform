import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { listAnalyses } from '@/services/resumeService';

/** Selected saved analysis (?analysis=id, newest by default) plus a picker control. */
export function useSelectedAnalysis() {
  const [params, setParams] = useSearchParams();
  const list = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses });
  const requested = params.get('analysis');
  const selected = list.data?.find((a) => a.id === requested) ?? list.data?.[0];
  const select = (id: string) => setParams({ analysis: id }, { replace: true });
  return { list, selected, select };
}
