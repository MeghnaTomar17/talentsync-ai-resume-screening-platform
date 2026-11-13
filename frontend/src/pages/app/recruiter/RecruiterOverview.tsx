import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Briefcase, History, Plus } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { JobStatusBadge } from '@/components/recruiter/JobStatusBadge';
import { listJobs, listScreeningBatches } from '@/services/recruiterService';
import { formatDate } from '@/utils/download';

export function RecruiterOverview({ name }: { name: string }) {
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: () => listJobs() });
  const batches = useQuery({ queryKey: ['screenings'], queryFn: listScreeningBatches });
  const all = jobs.data ?? [];
  const count = (status: string) => all.filter((j) => j.status === status).length;
  const candidates = all.reduce((sum, j) => sum + j.parsed_count, 0);

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Recruiter workspace</span>
          <h1>Welcome, {name}</h1>
          <p>Create jobs, screen resumes against confirmed requirements and review explainable rankings.</p>
        </div>
        <Link to="/app/jobs/new">
          <Button><Plus size={18} /> Create job</Button>
        </Link>
      </section>

      {jobs.isLoading ? (
        <div className="metric-grid"><Skeleton className="skeleton-card" /><Skeleton className="skeleton-card" /></div>
      ) : (
        <div className="metric-grid">
          <Card><CardHeader><CardDescription>Open jobs</CardDescription><CardTitle>{count('open')}</CardTitle></CardHeader></Card>
          <Card><CardHeader><CardDescription>Drafts / paused</CardDescription><CardTitle>{count('draft')} / {count('paused')}</CardTitle></CardHeader></Card>
          <Card><CardHeader><CardDescription>Closed jobs</CardDescription><CardTitle>{count('closed')}</CardTitle></CardHeader></Card>
          <Card><CardHeader><CardDescription>Resumes screened</CardDescription><CardTitle>{candidates}</CardTitle></CardHeader></Card>
        </div>
      )}

      <div className="dashboard-grid">
        <Card>
          <CardHeader>
            <Briefcase size={22} />
            <CardTitle>Recent jobs</CardTitle>
            <CardDescription>Most recently updated first.</CardDescription>
          </CardHeader>
          <CardContent className="job-list">
            {jobs.isError && <p className="field-error">Could not load jobs.</p>}
            {all.length === 0 && !jobs.isLoading && (
              <EmptyState title="No jobs yet" description="Create a job to start screening resumes." />
            )}
            {all.slice(0, 5).map((job) => (
              <Link className="list-link" key={job.id} to={`/app/jobs/${job.id}`}>
                <span>
                  <strong>{job.title}</strong>
                  <span className="muted-cell"> · {job.parsed_count} screened{job.failed_count ? `, ${job.failed_count} failed` : ''}</span>
                </span>
                <JobStatusBadge status={job.status} />
              </Link>
            ))}
            {all.length > 0 && <Link to="/app/jobs"><Button size="sm" variant="outline">All jobs</Button></Link>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <History size={22} />
            <CardTitle>Recent screening batches</CardTitle>
            <CardDescription>Uploads across all your jobs.</CardDescription>
          </CardHeader>
          <CardContent className="job-list">
            {(batches.data ?? []).length === 0 && <p className="muted-cell">No resumes uploaded yet.</p>}
            {(batches.data ?? []).slice(0, 5).map((b) => (
              <Link className="list-link" key={b.id} to={`/app/jobs/${b.job_id}`}>
                <span>
                  <strong>{b.job_title}</strong>
                  <span className="muted-cell"> · {formatDate(b.created_at)}</span>
                </span>
                <span className="muted-cell">{b.parsed_count}/{b.file_count} parsed</span>
              </Link>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
