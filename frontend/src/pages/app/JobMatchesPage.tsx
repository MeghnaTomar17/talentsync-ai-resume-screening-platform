import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AnalysisPicker } from '@/components/privacy/AnalysisPicker';
import { useSelectedAnalysis } from '@/hooks/useSelectedAnalysis';
import { getAnalysis } from '@/services/resumeService';
import type { JobMatch } from '@/types/api';

type SortKey = 'similarity' | 'skills';

function sortJobs(jobs: JobMatch[], key: SortKey) {
  const copy = [...jobs];
  if (key === 'skills') {
    copy.sort((a, b) => (b.matched_skills?.length ?? 0) - (a.matched_skills?.length ?? 0) || b.semantic_score - a.semantic_score);
  }
  return copy;
}

/** Sample-dataset job recommendations for a saved analysis, with the reasons behind each one. */
export function JobMatchesPage() {
  const { list, selected, select } = useSelectedAnalysis();
  const [sort, setSort] = useState<SortKey>('similarity');
  const record = useQuery({
    enabled: Boolean(selected),
    queryKey: ['analysis', selected?.id],
    queryFn: () => getAnalysis(selected!.id),
  });
  const result = record.data?.result;
  const jobs = sortJobs(result?.top_jobs ?? [], sort);
  const hasSignals = jobs.some((job) => job.matched_skills != null);

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Job matches</span>
          <h1>Recommended roles</h1>
          <p>
            The closest jobs to your resume in the sample job dataset, with the skills behind each match. These are sample
            records, not live vacancies.
          </p>
        </div>
      </section>

      <AnalysisPicker list={list} select={select} selected={selected} />

      {selected && record.isLoading && <Skeleton className="skeleton-card" />}
      {selected && record.isError && <EmptyState title="Could not load the analysis" description="Reload the page to try again." />}

      {result && (
        <>
          {result.job_data_note && <p className="muted-note">{result.job_data_note}</p>}
          {result.retrieval_method === 'tfidf' && (
            <p className="muted-note">Semantic search was unavailable for this analysis, so keyword (TF-IDF) similarity was used.</p>
          )}
          {!hasSignals && jobs.length > 0 && (
            <p className="muted-note">
              This analysis was saved before skill signals were added. Run a new analysis to see matched and missing skills per job.
            </p>
          )}
          <div className="toolbar">
            <label className="field-label inline">
              Sort by
              <select className="select" onChange={(e) => setSort(e.target.value as SortKey)} value={sort}>
                <option value="similarity">Similarity</option>
                <option value="skills">Skills matched</option>
              </select>
            </label>
          </div>
          {jobs.length === 0 && (
            <EmptyState title="No recommendations" description="No sample job could be matched to this resume." />
          )}
          <div className="job-list">
            {jobs.map((job, index) => (
              <Card key={`${job.job_title}-${index}`}>
                <CardHeader>
                  <div className="card-title-row">
                    <CardTitle>{job.job_title}</CardTitle>
                    <span className="score-pill" title="Similarity between your resume and this job description">
                      {Math.round(job.semantic_score)}% similar
                    </span>
                  </div>
                  <CardDescription>
                    Source: {job.source === 'provided' ? 'your job description' : 'sample dataset (not a live vacancy)'}
                    {' · '}organization not available in the dataset
                  </CardDescription>
                </CardHeader>
                <CardContent className="form-stack">
                  {job.match_explanation && <p>{job.match_explanation}</p>}
                  {job.matched_skills != null && (
                    <div>
                      <strong className="label-small">Skills you show</strong>
                      <div className="badge-row">
                        {job.matched_skills.length === 0 && <span className="muted-cell">None of this job's detected skills.</span>}
                        {job.matched_skills.map((skill) => <Badge className="badge-success" key={skill}>{skill}</Badge>)}
                      </div>
                    </div>
                  )}
                  {job.missing_skills != null && job.missing_skills.length > 0 && (
                    <div>
                      <strong className="label-small">Skills to add or evidence better</strong>
                      <div className="badge-row">
                        {job.missing_skills.slice(0, 10).map((skill) => <Badge className="badge-warning" key={skill}>{skill}</Badge>)}
                        {job.missing_skills.length > 10 && <span className="muted-cell">+{job.missing_skills.length - 10} more</span>}
                      </div>
                    </div>
                  )}
                  <details>
                    <summary className="details-summary">Job description excerpt</summary>
                    <p className="muted-note">{job.job_description.slice(0, 600)}{job.job_description.length > 600 ? '…' : ''}</p>
                  </details>
                </CardContent>
              </Card>
            ))}
          </div>
          <div className="form-actions wrap">
            <Link to={`/app/skill-gaps?analysis=${selected!.id}`}><Button variant="outline">See skill gaps</Button></Link>
            <Link to="/app/upload"><Button variant="ghost">Analyze against a specific job</Button></Link>
          </div>
        </>
      )}
    </div>
  );
}
