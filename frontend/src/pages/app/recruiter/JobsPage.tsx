import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Briefcase, Plus } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { JobStatusBadge } from '@/components/recruiter/JobStatusBadge';
import { listJobs } from '@/services/recruiterService';
import type { JobStatus } from '@/types/api';

const filters: { value: '' | JobStatus; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'open', label: 'Open' },
  { value: 'draft', label: 'Draft' },
  { value: 'paused', label: 'Paused' },
  { value: 'closed', label: 'Closed' },
];

export function JobsPage() {
  const [params, setParams] = useSearchParams();
  const status = (params.get('status') ?? '') as '' | JobStatus;
  const jobs = useQuery({ queryKey: ['jobs', status], queryFn: () => listJobs(status || undefined) });

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Jobs</span>
          <h1>Your jobs</h1>
          <p>Only you can see these jobs and the resumes screened for them.</p>
        </div>
        <Link to="/app/jobs/new"><Button><Plus size={18} /> Create job</Button></Link>
      </section>

      <div aria-label="Filter by status" className="segmented" role="group">
        {filters.map((f) => (
          <button
            aria-pressed={status === f.value}
            className={status === f.value ? 'segment active' : 'segment'}
            key={f.label}
            onClick={() => setParams(f.value ? { status: f.value } : {}, { replace: true })}
            type="button"
          >
            {f.label}
          </button>
        ))}
      </div>

      {jobs.isLoading && <Skeleton className="skeleton-card" />}
      {jobs.isError && <EmptyState title="Could not load jobs" description="Reload the page to try again." />}
      {jobs.data?.length === 0 && (
        <EmptyState icon={<Briefcase size={30} />} title={status ? `No ${status} jobs` : 'No jobs yet'} description="Create a job to start screening resumes." />
      )}
      {(jobs.data?.length ?? 0) > 0 && (
        <Card>
          <CardContent>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col">Job</th>
                    <th scope="col">Status</th>
                    <th scope="col">Required skills</th>
                    <th scope="col">Candidates</th>
                    <th scope="col">Updated</th>
                  </tr>
                </thead>
                <tbody>
                  {jobs.data?.map((job) => (
                    <tr key={job.id}>
                      <td>
                        <Link className="table-link" to={`/app/jobs/${job.id}`}>{job.title}</Link>
                        {job.organization && <div className="muted-cell">{job.organization}</div>}
                      </td>
                      <td><JobStatusBadge status={job.status} /></td>
                      <td className="muted-cell">{job.required_skills.slice(0, 5).join(', ') || '—'}{job.required_skills.length > 5 ? '…' : ''}</td>
                      <td>
                        {job.parsed_count} screened
                        {job.failed_count > 0 && <span className="muted-cell"> · {job.failed_count} failed</span>}
                        {job.stale_count > 0 && <span className="muted-cell"> · {job.stale_count} need re-score</span>}
                      </td>
                      <td className="muted-cell">{new Date(job.updated_at).toLocaleDateString()}</td>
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
