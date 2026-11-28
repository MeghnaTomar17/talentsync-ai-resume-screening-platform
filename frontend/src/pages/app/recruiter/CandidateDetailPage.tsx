import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Progress } from '@/components/ui/Progress';
import { Skeleton } from '@/components/ui/Skeleton';
import { formatScore } from '@/lib/candidates';
import { getCandidate, getJob } from '@/services/recruiterService';

export function CandidateDetailPage() {
  const { jobId = '', candidateId = '' } = useParams();
  const job = useQuery({ queryKey: ['job', jobId], queryFn: () => getJob(jobId) });
  const candidate = useQuery({ queryKey: ['candidate', jobId, candidateId], queryFn: () => getCandidate(jobId, candidateId) });

  if (candidate.isLoading) return <Skeleton className="skeleton-card tall" />;
  if (candidate.isError || !candidate.data) {
    return <EmptyState title="Candidate not found" description="They may have been removed from this job." />;
  }
  const c = candidate.data;
  const meta = c.extraction_metadata;
  const breakdown = c.result?.score_breakdown;

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Candidate · {job.data?.title ?? 'Job'}</span>
          <h1>{c.label}</h1>
          <p>
            {c.rank ? `Rank ${c.rank} in this job` : c.parse_status === 'failed' ? 'Not ranked: the file could not be processed' : 'Not ranked'}
            {c.scoring_version ? ` · scoring ${c.scoring_version}` : ''}
            {c.scored_at ? ` · scored ${new Date(c.scored_at).toLocaleString()}` : ''}
          </p>
          {c.stale && <p className="muted-note">Scored before the job requirements last changed. Re-score the job for a current score.</p>}
        </div>
        <Link to={`/app/jobs/${jobId}`}><Button variant="outline">Back to ranking</Button></Link>
      </section>

      {c.parse_status === 'failed' ? (
        <Card>
          <CardHeader><CardTitle>File could not be processed</CardTitle></CardHeader>
          <CardContent><p>{c.error_message}</p><p className="muted-cell">Code: {c.error_code}. Retry it from the ranking with another file.</p></CardContent>
        </Card>
      ) : (
        <>
          <div className="metric-grid">
            <Card><CardHeader><CardDescription>Overall score</CardDescription><CardTitle>{formatScore(c.ats_score)}</CardTitle></CardHeader></Card>
            <Card><CardHeader><CardDescription>Semantic similarity</CardDescription><CardTitle>{formatScore(c.semantic_score)}</CardTitle></CardHeader></Card>
            <Card><CardHeader><CardDescription>Required-skill overlap</CardDescription><CardTitle>{formatScore(c.skill_overlap_score)}</CardTitle></CardHeader></Card>
            <Card><CardHeader><CardDescription>Resume quality</CardDescription><CardTitle>{formatScore(c.quality_score)}</CardTitle></CardHeader></Card>
          </div>

          {breakdown && (
            <Card>
              <CardHeader>
                <CardTitle>Why this score?</CardTitle>
                <CardDescription>{breakdown.formula}</CardDescription>
              </CardHeader>
              <CardContent className="page-stack">
                {[
                  ['Semantic similarity', breakdown.components.semantic_similarity],
                  ['Skill overlap', breakdown.components.skill_overlap],
                  ['Resume quality', breakdown.components.resume_quality],
                ].map(([label, component]) => {
                  const comp = component as typeof breakdown.components.skill_overlap;
                  return (
                    <div className="breakdown-row" key={label as string}>
                      <div className="breakdown-label">
                        <strong>{label as string}</strong>
                        <span>{comp.contribution.toFixed(1)} / {comp.max_contribution.toFixed(0)} pts</span>
                      </div>
                      <Progress label={`${label as string} score`} value={comp.score} />
                    </div>
                  );
                })}
                {(c.result?.explanation?.length ?? 0) > 0 && (
                  <ul className="explanation-list">{c.result?.explanation?.map((r) => <li key={r}>{r}</li>)}</ul>
                )}
                <p className="muted-cell">
                  Skill overlap compares against the job's {c.result?.job_skills_source === 'required' ? 'required skills' : 'skills detected in the description (no required skills were set)'}.
                </p>
              </CardContent>
            </Card>
          )}

          <div className="analysis-grid">
            <Card>
              <CardHeader><CardTitle>Required skills</CardTitle></CardHeader>
              <CardContent className="form-stack">
                <div className="badge-row">
                  {c.matched_skills.map((s) => <Badge className="badge-success" key={s}>{s}</Badge>)}
                  {c.matched_skills.length === 0 && <span className="muted-cell">None matched.</span>}
                </div>
                {c.partial_matches.length > 0 && (
                  <ul className="gap-list">
                    {c.partial_matches.map((p) => (
                      <li key={p.skill}><Badge className="badge-warning">{p.skill}</Badge><span className="muted-cell">related: {p.related_skills.join(', ')}</span></li>
                    ))}
                  </ul>
                )}
                <div className="badge-row">
                  {c.missing_skills.filter((s) => !c.partial_matches.some((p) => p.skill === s)).map((s) => (
                    <Badge className="badge-danger" key={s}>{s}</Badge>
                  ))}
                </div>
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Preferred skills</CardTitle><CardDescription>Shown for context; not part of the score.</CardDescription></CardHeader>
              <CardContent className="badge-row">
                {c.preferred_matched.map((s) => <Badge className="badge-success" key={s}>{s}</Badge>)}
                {c.preferred_missing.map((s) => <Badge key={s}>{s} (not found)</Badge>)}
                {c.preferred_matched.length + c.preferred_missing.length === 0 && <span className="muted-cell">The job has no preferred skills.</span>}
              </CardContent>
            </Card>
          </div>

          {(c.result?.skill_details?.length ?? 0) > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Evidence</CardTitle>
                <CardDescription>Where each skill appears in the resume. A mention is not a measure of proficiency.</CardDescription>
              </CardHeader>
              <CardContent>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead><tr><th scope="col">Skill</th><th scope="col">Found in</th><th scope="col">Evidence</th></tr></thead>
                    <tbody>
                      {c.result?.skill_details?.map((d) => (
                        <tr key={d.skill}>
                          <td><strong>{d.skill}</strong></td>
                          <td>{d.evidence_type === 'skills_list' ? 'Skills list' : 'Text'}{d.section ? ` · ${d.section}` : ''}</td>
                          <td className="evidence-cell">{d.evidence}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Extraction quality</CardTitle>
          <CardDescription>
            {meta.page_count ?? '?'} page(s) · {meta.word_count ?? '?'} words · parser {meta.parser_used ?? 'unknown'}
            {meta.quality_indicator != null ? ` · quality indicator ${meta.quality_indicator}/100 (heuristic)` : ''}
            {meta.ocr_used ? ' · OCR used' : ''}
          </CardDescription>
        </CardHeader>
        <CardContent className="form-stack">
          {(meta.warnings?.length ?? 0) > 0 && <ul className="notice-list">{meta.warnings?.map((w) => <li key={w}>{w}</li>)}</ul>}
          {c.extracted_text && (
            <details>
              <summary className="details-summary">Extracted text (as read by the parser)</summary>
              <pre className="extracted-text">{c.extracted_text}</pre>
            </details>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
