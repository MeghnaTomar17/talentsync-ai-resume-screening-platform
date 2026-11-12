import { Link } from 'react-router-dom';
import Button from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import type { AnalysisSummary } from '@/types/api';

export function AnalysisPicker({
  list,
  selected,
  select,
}: {
  list: { data?: AnalysisSummary[]; isLoading: boolean; isError: boolean };
  selected?: AnalysisSummary;
  select: (id: string) => void;
}) {
  if (list.isLoading) return <Skeleton className="skeleton-card" />;
  if (list.isError) return <EmptyState title="Could not load analyses" description="Reload the page to try again." />;
  if (!selected) {
    return (
      <div className="page-stack">
        <EmptyState title="No analysis yet" description="Analyze a resume first; this feature works from a saved analysis." />
        <div className="form-actions center"><Link to="/app/upload"><Button>Upload resume</Button></Link></div>
      </div>
    );
  }
  return (
    <label className="field-label">
      Analysis
      <select className="select" onChange={(event) => select(event.target.value)} value={selected.id}>
        {list.data?.map((a) => (
          <option key={a.id} value={a.id}>
            {new Date(a.created_at).toLocaleDateString()} · {a.resume_name} v{a.version_number} · {a.job_title || 'sample job match'}
          </option>
        ))}
      </select>
    </label>
  );
}
