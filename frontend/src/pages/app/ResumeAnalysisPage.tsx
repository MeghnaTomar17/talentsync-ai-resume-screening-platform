import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { useToast } from '@/hooks/useToast';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Progress } from '@/components/ui/Progress';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { deleteAnalysis, getAnalysis, getResumeVersion, listAnalyses } from '@/services/resumeService';
import type { ScoreBreakdown } from '@/types/api';

const colors = ['#2563eb', '#10b981', '#8b5cf6', '#f59e0b'];

function breakdownRows(breakdown: ScoreBreakdown) {
  return [
    { label: 'Semantic similarity', component: breakdown.components.semantic_similarity },
    { label: 'Skill overlap', component: breakdown.components.skill_overlap },
    { label: 'Resume quality', component: breakdown.components.resume_quality },
  ];
}

function Loading() {
  return (
    <div className="page-stack" aria-busy="true">
      <Skeleton className="skeleton-heading" />
      <div className="metric-grid"><Skeleton className="skeleton-card" /><Skeleton className="skeleton-card" /></div>
    </div>
  );
}

/** /app/analysis (no id) opens the newest saved analysis. */
function LatestAnalysisRedirect() {
  const list = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses });
  if (list.isLoading) return <Loading />;
  if (list.isError) return <EmptyState title="Could not load analyses" description="Reload the page to try again." />;
  const latest = list.data?.[0];
  if (!latest) {
    return (
      <div className="page-stack">
        <EmptyState title="No analysis yet" description="Upload a resume first to see ATS and matching insights." />
        <div className="form-actions center"><Link to="/app/upload"><Button>Upload resume</Button></Link></div>
      </div>
    );
  }
  return <Navigate replace to={`/app/analysis/${latest.id}`} />;
}

export function ResumeAnalysisPage() {
  const { analysisId } = useParams();
  if (!analysisId) return <LatestAnalysisRedirect />;
  return <AnalysisView analysisId={analysisId} />;
}

function AnalysisView({ analysisId }: { analysisId: string }) {
  const record = useQuery({ queryKey: ['analysis', analysisId], queryFn: () => getAnalysis(analysisId) });
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const remove = useMutation({
    mutationFn: () => deleteAnalysis(analysisId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      queryClient.removeQueries({ queryKey: ['analysis', analysisId] });
      showToast('Analysis deleted.');
      navigate('/app/history', { replace: true });
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Delete failed', 'error'),
  });
  const versionQuery = useQuery({
    enabled: Boolean(record.data),
    queryKey: ['resume-version', record.data?.resume_id, record.data?.version_number],
    queryFn: () => getResumeVersion(record.data!.resume_id, record.data!.version_number),
  });

  if (record.isLoading) return <Loading />;
  if (record.isError || !record.data) {
    return <EmptyState title="Analysis not found" description="It may have been deleted. Open Analysis History to see saved analyses." />;
  }
  const analysis = record.data.result;
  const upload = versionQuery.data ? { extraction_metadata: versionQuery.data.extraction_metadata } : undefined;

  const scoreData = [
    { name: 'ATS', value: analysis.ats_score || 0 },
    { name: 'Semantic', value: analysis.semantic_score || 0 },
    { name: 'Skill overlap', value: analysis.skill_overlap_score || 0 },
    { name: 'Quality', value: analysis.quality_report?.quality_score || 0 },
  ];

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Analysis dashboard</span>
          <h1>{analysis.best_match?.job_title || 'Resume analysis'}</h1>
          <p>
            {analysis.job_source === 'provided'
              ? 'Scored against the job description you provided.'
              : 'Scored against the best matching job from the sample job dataset.'}{' '}
            ATS scoring, parser quality, skills, and top semantic job matches.
          </p>
          <p className="muted-note">
            {record.data.resume_name} · version {record.data.version_number} · analysed{' '}
            {new Date(record.data.created_at).toLocaleString()} · scoring {record.data.scoring_version} · extractor{' '}
            {record.data.extractor_version} (vocabulary {record.data.vocabulary_version})
          </p>
          {analysis.job_data_note && analysis.job_source !== 'provided' && <p className="muted-note">{analysis.job_data_note}</p>}
          {(analysis.retrieval_method === 'tfidf' || analysis.semantic_method === 'tfidf') && (
            <p className="muted-note">
              Semantic search was unavailable, so keyword (TF-IDF) matching was used for this analysis.
            </p>
          )}
        </div>
        <div className="heading-actions">
          <Link to={`/app/job-matches?analysis=${analysisId}`}><Button size="sm" variant="outline">Job matches</Button></Link>
          <Link to={`/app/skill-gaps?analysis=${analysisId}`}><Button size="sm" variant="outline">Skill gaps</Button></Link>
          <Link to={`/app/compare?first=${analysisId}`}><Button size="sm" variant="outline">Compare…</Button></Link>
          <ConfirmButton disabled={remove.isPending} onConfirm={() => remove.mutate()} question="Delete this analysis?">
            Delete
          </ConfirmButton>
        </div>
      </section>

      {record.data.job_source === 'provided' && record.data.job_description && (
        <details className="card context-details">
          <summary className="details-summary">Job description used for this analysis</summary>
          <p className="markdown-copy">{record.data.job_description}</p>
        </details>
      )}

      <div className="metric-grid">
        {scoreData.map((metric) => (
          <Card key={metric.name}>
            <CardHeader>
              <CardDescription>{metric.name} Score</CardDescription>
              <CardTitle>{Math.round(metric.value)}%</CardTitle>
            </CardHeader>
          </Card>
        ))}
        <Card>
          <CardHeader>
            <CardDescription>Parser Used</CardDescription>
            <CardTitle>{upload?.extraction_metadata?.parser_used || 'Unknown'}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Extraction quality indicator</CardDescription>
            <CardTitle>{upload?.extraction_metadata?.quality_indicator ?? upload?.extraction_metadata?.confidence ?? '—'}/100</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Resume Type</CardDescription>
            <CardTitle>{analysis.quality_report?.resume_type || 'Unknown'}</CardTitle>
          </CardHeader>
        </Card>
      </div>

      <div className="analysis-grid">
        <Card>
          <CardHeader>
            <CardTitle>Score signals</CardTitle>
            <CardDescription>Each signal on a 0–100 scale. The ATS score combines the other three (see “Why this score?”).</CardDescription>
          </CardHeader>
          <CardContent className="chart-wrap">
            <div aria-hidden="true">
              <ResponsiveContainer height={240} width="100%">
                <BarChart accessibilityLayer={false} data={scoreData} layout="vertical" margin={{ left: 24, right: 16 }}>
                  <XAxis domain={[0, 100]} tick={{ fontSize: 12 }} type="number" />
                  <YAxis dataKey="name" tick={{ fontSize: 12 }} type="category" width={90} />
                  <Tooltip />
                  <Bar dataKey="value" radius={4}>
                    {scoreData.map((entry, index) => (
                      <Cell fill={colors[index % colors.length]} key={entry.name} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
            <table className="sr-only">
              <caption>Score signals</caption>
              <tbody>
                {scoreData.map((row) => (
                  <tr key={row.name}><th scope="row">{row.name}</th><td>{Math.round(row.value)} out of 100</td></tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Skill categories</CardTitle>
            <CardDescription>{analysis.skill_count} skills detected.</CardDescription>
          </CardHeader>
          <CardContent className="category-list">
            {Object.entries(analysis.categorized_skills).map(([category, skills]) => (
              <div key={category}>
                <strong>{category}</strong>
                <div className="badge-row">
                  {skills.map((skill) => <Badge key={skill}>{skill}</Badge>)}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      <div className="analysis-grid">
        <Card>
          <CardHeader><CardTitle>Matched Skills</CardTitle></CardHeader>
          <CardContent className="badge-row">
            {analysis.matched_skills.length === 0 && <span className="muted-cell">None of the job's skills were found in the resume.</span>}
            {analysis.matched_skills.map((skill) => <Badge className="badge-success" key={skill}>{skill}</Badge>)}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Missing Skills</CardTitle></CardHeader>
          <CardContent className="badge-row">
            {analysis.missing_skills.length === 0 && <span className="muted-cell">No missing skills for this job.</span>}
            {analysis.missing_skills.map((skill) => <Badge className="badge-warning" key={skill}>{skill}</Badge>)}
          </CardContent>
        </Card>
      </div>

      {(analysis.partial_matches?.length ?? 0) > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Partially covered skills</CardTitle>
            <CardDescription>Missing skills where the resume shows a closely related skill.</CardDescription>
          </CardHeader>
          <CardContent className="job-list">
            {analysis.partial_matches?.map((partial) => (
              <div className="partial-row" key={partial.skill}>
                <Badge className="badge-warning">{partial.skill}</Badge>
                <span>related: {partial.related_skills.join(', ')}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {analysis.score_breakdown && (
        <Card>
          <CardHeader>
            <CardTitle>Why this score?</CardTitle>
            <CardDescription>{analysis.score_breakdown.formula}</CardDescription>
          </CardHeader>
          <CardContent className="page-stack">
            {breakdownRows(analysis.score_breakdown).map((row) => (
              <div className="breakdown-row" key={row.label}>
                <div className="breakdown-label">
                  <strong>{row.label}</strong>
                  <span>
                    {row.component.contribution.toFixed(1)} / {row.component.max_contribution.toFixed(0)} pts
                  </span>
                </div>
                <Progress label={`${row.label} score`} value={row.component.score} />
              </div>
            ))}
            {(analysis.explanation?.length ?? 0) > 0 && (
              <ul className="explanation-list">
                {analysis.explanation?.map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            )}
          </CardContent>
        </Card>
      )}

      {(analysis.skill_details?.length ?? 0) > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Where each skill was found</CardTitle>
            <CardDescription>
              Evidence from your resume. A mention shows where a skill appears, not how well you know it.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr><th scope="col">Skill</th><th scope="col">Found in</th><th scope="col">Evidence</th></tr>
                </thead>
                <tbody>
                  {analysis.skill_details?.map((detail) => (
                    <tr key={detail.skill}>
                      <td><strong>{detail.skill}</strong><br /><span className="muted-cell">{detail.category}</span></td>
                      <td>{detail.evidence_type === 'skills_list' ? 'Skills list' : 'Text'}{detail.section ? ` · ${detail.section}` : ''}{detail.mentions > 1 ? ` · ${detail.mentions}×` : ''}</td>
                      <td className="evidence-cell">{detail.evidence}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Top job matches</CardTitle>
          <CardDescription>
            Closest jobs in the sample dataset ({analysis.retrieval_method === 'tfidf' ? 'keyword matching' : 'semantic retrieval'}).
            These are sample records, not live vacancies.
          </CardDescription>
        </CardHeader>
        <CardContent className="job-list">
          {analysis.top_jobs.map((job, index) => (
            <div className="job-row" key={`${job.job_title}-${index}`}>
              <span>{index + 1}</span>
              <div>
                <strong>{job.job_title}</strong>
                <p>{job.match_explanation || `${job.job_description.slice(0, 160)}...`}</p>
              </div>
              <b>{Math.round(job.semantic_score)}%</b>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
