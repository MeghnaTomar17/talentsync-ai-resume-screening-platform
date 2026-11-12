import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { FileText, History, UploadCloud, Users } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { useAuth } from '@/hooks/useAuth';
import { listAnalyses, listResumes } from '@/services/resumeService';

function formatDate(value: string) {
  return new Date(value).toLocaleString();
}

function RecruiterOverview({ name }: { name: string }) {
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Recruiter workspace</span>
          <h1>Welcome, {name}</h1>
          <p>Screen a batch of resumes against one job description and review the score explanations.</p>
        </div>
        <Link to="/app/ranking">
          <Button><Users size={18} /> Screen candidates</Button>
        </Link>
      </section>
      <Card>
        <CardHeader>
          <CardTitle>What is available now</CardTitle>
          <CardDescription>
            Candidate screening ranks uploaded resumes for one job description. Screening results are not saved yet;
            saved jobs and screening history come in a later release.
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}

export function DashboardPage() {
  const { user } = useAuth();
  const isCandidate = user?.role === 'candidate';
  const resumes = useQuery({ queryKey: ['resumes'], queryFn: listResumes, enabled: isCandidate });
  const analyses = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses, enabled: isCandidate });

  if (!user) return null;
  if (!isCandidate) return <RecruiterOverview name={user.display_name} />;

  const latest = analyses.data?.[0];
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Overview</span>
          <h1>Welcome, {user.display_name}</h1>
          <p>Your resumes and analyses are saved to your account.</p>
        </div>
        <Link to="/app/upload">
          <Button><UploadCloud size={18} /> Analyze a resume</Button>
        </Link>
      </section>

      {resumes.isLoading || analyses.isLoading ? (
        <div className="metric-grid"><Skeleton className="skeleton-card" /><Skeleton className="skeleton-card" /></div>
      ) : (
        <div className="metric-grid">
          <Card><CardHeader><CardDescription>Resumes</CardDescription><CardTitle>{resumes.data?.length ?? 0}</CardTitle></CardHeader></Card>
          <Card><CardHeader><CardDescription>Saved analyses</CardDescription><CardTitle>{analyses.data?.length ?? 0}</CardTitle></CardHeader></Card>
          <Card>
            <CardHeader>
              <CardDescription>Latest ATS score</CardDescription>
              <CardTitle>{latest?.ats_score != null ? Math.round(latest.ats_score) : '—'}</CardTitle>
            </CardHeader>
          </Card>
        </div>
      )}

      <div className="dashboard-grid">
        <Card>
          <CardHeader>
            <History size={22} />
            <CardTitle>Latest analysis</CardTitle>
            <CardDescription>
              {latest
                ? `${latest.resume_name} (v${latest.version_number}) · ${latest.job_title || 'Best sample-job match'} · ${formatDate(latest.created_at)}`
                : 'No analysis yet. Upload a PDF resume to begin.'}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Link to={latest ? `/app/analysis/${latest.id}` : '/app/upload'}>
              <Button variant="outline">{latest ? 'Open analysis' : 'Upload resume'}</Button>
            </Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <FileText size={22} />
            <CardTitle>My resumes</CardTitle>
            <CardDescription>Review extraction quality, upload new versions or delete resumes.</CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/app/resumes"><Button variant="outline">Manage resumes</Button></Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
