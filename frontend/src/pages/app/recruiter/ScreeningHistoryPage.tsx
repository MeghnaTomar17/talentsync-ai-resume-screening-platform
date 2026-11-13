import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { History } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Card, CardContent, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { listScreeningBatches } from '@/services/recruiterService';
import { formatDate } from '@/utils/download';

const statusText = { completed: 'Completed', completed_with_errors: 'Some files failed', failed: 'All files failed', processing: 'Processing' };

export function ScreeningHistoryPage() {
  const batches = useQuery({ queryKey: ['screenings'], queryFn: listScreeningBatches });
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Screening history</span>
          <h1>Uploaded batches</h1>
          <p>Every resume upload across your jobs, newest first.</p>
        </div>
      </section>
      {batches.isLoading && <Skeleton className="skeleton-card" />}
      {batches.isError && <EmptyState title="Could not load screening history" description="Reload the page to try again." />}
      {batches.data?.length === 0 && <EmptyState icon={<History size={30} />} title="No uploads yet" description="Open a job and upload resumes to screen them." />}
      {(batches.data?.length ?? 0) > 0 && (
        <Card>
          <CardContent>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr><th scope="col">Date</th><th scope="col">Job</th><th scope="col">Result</th><th scope="col">Files</th></tr>
                </thead>
                <tbody>
                  {batches.data?.map((b) => (
                    <tr key={b.id}>
                      <td>{formatDate(b.created_at)}</td>
                      <td><Link className="table-link" to={`/app/jobs/${b.job_id}`}>{b.job_title}</Link></td>
                      <td>
                        <Badge className={b.status === 'completed' ? 'badge-success' : b.status === 'failed' ? 'badge-danger' : 'badge-warning'}>
                          {statusText[b.status]}
                        </Badge>
                      </td>
                      <td className="muted-cell">
                        {b.file_count} uploaded · {b.parsed_count} parsed · {b.failed_count} failed · {b.duplicate_count} duplicate
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
