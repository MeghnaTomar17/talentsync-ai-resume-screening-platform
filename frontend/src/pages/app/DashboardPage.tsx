import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Briefcase, FileText, History, Target, UploadCloud } from 'lucide-react';
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { useAuth } from '@/hooks/useAuth';
import { getAnalysis, listAnalyses, listResumes } from '@/services/resumeService';
import { RecruiterOverview } from '@/pages/app/recruiter/RecruiterOverview';
import { formatDate } from '@/utils/download';

export function DashboardPage() {
  const { user } = useAuth();
  if (!user) return null;
  if (user.role === 'recruiter') return <RecruiterOverview name={user.display_name} />;
  return <CandidateOverview name={user.display_name} targetRole={user.target_role} />;
}

function CandidateOverview({ name, targetRole }: { name: string; targetRole?: string | null }) {
  const resumes = useQuery({ queryKey: ['resumes'], queryFn: listResumes });
  const analyses = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses });
  const latest = analyses.data?.[0];
  const latestDetail = useQuery({
    enabled: Boolean(latest),
    queryKey: ['analysis', latest?.id],
    queryFn: () => getAnalysis(latest!.id),
  });
  // Oldest first for the trend; only analyses that produced a score
  const trend = [...(analyses.data ?? [])]
    .reverse()
    .filter((a) => a.ats_score != null)
    .map((a) => ({
      date: new Date(a.created_at).toLocaleDateString(),
      score: Math.round(a.ats_score as number),
      label: `${a.resume_name} v${a.version_number} · ${a.job_title || 'sample job'}`,
    }));
  const missing = latestDetail.data?.result.missing_skills ?? [];

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Overview</span>
          <h1>Welcome, {name}</h1>
          <p>
            Your resumes and analyses are saved to your account.
            {targetRole ? ` Target role: ${targetRole}.` : ' Set a target role in Account & Privacy to use it as your default.'}
          </p>
        </div>
        <Link to="/app/upload">
          <Button><UploadCloud size={18} /> Analyze a resume</Button>
        </Link>
      </section>

      {resumes.isLoading || analyses.isLoading ? (
        <div className="metric-grid"><Skeleton className="skeleton-card" /><Skeleton className="skeleton-card" /></div>
      ) : (
        <div className="metric-grid three">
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

      {trend.length >= 2 && (
        <Card>
          <CardHeader>
            <CardTitle>ATS score over time</CardTitle>
            <CardDescription>
              Each point is one saved analysis. Scores against different jobs are not directly comparable — use Compare in
              Analysis History for a like-for-like view.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="chart-wrap" aria-hidden="true">
              <ResponsiveContainer height={240} width="100%">
                <LineChart accessibilityLayer={false} data={trend} margin={{ left: -16, right: 12, top: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                  <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Line dataKey="score" stroke="#2563eb" strokeWidth={2} type="monotone" />
                </LineChart>
              </ResponsiveContainer>
            </div>
            <table className="sr-only">
              <caption>ATS score by analysis, oldest first</caption>
              <thead><tr><th scope="col">Date</th><th scope="col">Analysis</th><th scope="col">ATS score</th></tr></thead>
              <tbody>
                {trend.map((point, index) => (
                  <tr key={index}><td>{point.date}</td><td>{point.label}</td><td>{point.score}</td></tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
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
            <Target size={22} />
            <CardTitle>Top skill gaps</CardTitle>
            <CardDescription>
              {latest ? `Missing for ${latest.job_title || 'the best sample-job match'} in your latest analysis.` : 'Appears after your first analysis.'}
            </CardDescription>
          </CardHeader>
          <CardContent className="form-stack">
            {latest && latestDetail.isLoading && <Skeleton className="skeleton-line" />}
            {latest && latestDetail.data && (
              <div className="badge-row">
                {missing.length === 0 && <span className="muted-cell">No missing skills for that job.</span>}
                {missing.slice(0, 8).map((skill) => <Badge className="badge-warning" key={skill}>{skill}</Badge>)}
              </div>
            )}
            {latest && <Link to={`/app/skill-gaps?analysis=${latest.id}`}><Button variant="outline">View skill gaps</Button></Link>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <Briefcase size={22} />
            <CardTitle>Job matches</CardTitle>
            <CardDescription>Closest roles in the sample job dataset, with matched and missing skills.</CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/app/job-matches"><Button disabled={!latest} variant="outline">See job matches</Button></Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <FileText size={22} />
            <CardTitle>My resumes</CardTitle>
            <CardDescription>Review extraction quality, upload new versions, download or delete resumes.</CardDescription>
          </CardHeader>
          <CardContent>
            <Link to="/app/resumes"><Button variant="outline">Manage resumes</Button></Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
