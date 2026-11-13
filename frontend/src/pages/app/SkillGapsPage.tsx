import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AnalysisPicker } from '@/components/privacy/AnalysisPicker';
import { useSelectedAnalysis } from '@/hooks/useSelectedAnalysis';
import { getAnalysis } from '@/services/resumeService';
import { missingAcrossJobs } from '@/lib/skills';

export function SkillGapsPage() {
  const { list, selected, select } = useSelectedAnalysis();
  const record = useQuery({
    enabled: Boolean(selected),
    queryKey: ['analysis', selected?.id],
    queryFn: () => getAnalysis(selected!.id),
  });
  const result = record.data?.result;
  const evidence = new Map((result?.skill_details ?? []).map((detail) => [detail.skill, detail]));
  const partial = new Map((result?.partial_matches ?? []).map((p) => [p.skill, p.related_skills]));
  const missingOnly = (result?.missing_skills ?? []).filter((skill) => !partial.has(skill));
  const acrossJobs = result ? missingAcrossJobs(result).slice(0, 12) : [];
  const jobCount = result?.top_jobs.filter((job) => job.missing_skills != null).length ?? 0;

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Skill gaps</span>
          <h1>{result?.best_match?.job_title ? `Gaps for ${result.best_match.job_title}` : 'Skill gaps'}</h1>
          <p>
            Matched, partially covered and missing skills for the job this analysis compared against. A missing skill may
            simply be absent from the resume text — add evidence if you have the experience.
          </p>
        </div>
      </section>

      <AnalysisPicker list={list} select={select} selected={selected} />

      {selected && record.isLoading && <Skeleton className="skeleton-card" />}
      {selected && record.isError && <EmptyState title="Could not load the analysis" description="Reload the page to try again." />}

      {result && !result.best_match && (
        <EmptyState title="No job to compare" description="This analysis has no target job. Analyze again with a job description." />
      )}

      {result?.best_match && (
        <>
          <div className="metric-grid three">
            <Card><CardHeader><CardDescription>Matched</CardDescription><CardTitle>{result.matched_skills.length}</CardTitle></CardHeader></Card>
            <Card><CardHeader><CardDescription>Partially covered</CardDescription><CardTitle>{partial.size}</CardTitle></CardHeader></Card>
            <Card><CardHeader><CardDescription>Missing</CardDescription><CardTitle>{missingOnly.length}</CardTitle></CardHeader></Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Matched skills</CardTitle>
              <CardDescription>Job skills found in your resume, with where they were found.</CardDescription>
            </CardHeader>
            <CardContent>
              {result.matched_skills.length === 0 ? (
                <p className="muted-cell">None of the job's skills were found in the resume.</p>
              ) : (
                <ul className="gap-list">
                  {result.matched_skills.map((skill) => (
                    <li key={skill}>
                      <Badge className="badge-success">{skill}</Badge>
                      <span className="muted-cell">{evidence.get(skill)?.evidence ?? 'Found in the resume'}</span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          {partial.size > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Partially covered</CardTitle>
                <CardDescription>Missing skills where your resume shows a closely related skill. Related is not the same as equivalent.</CardDescription>
              </CardHeader>
              <CardContent>
                <ul className="gap-list">
                  {[...partial.entries()].map(([skill, related]) => (
                    <li key={skill}>
                      <Badge className="badge-warning">{skill}</Badge>
                      <span className="muted-cell">related in your resume: {related.join(', ')}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Missing skills</CardTitle>
              <CardDescription>Skills the job mentions that were not found in your resume.</CardDescription>
            </CardHeader>
            <CardContent className="badge-row">
              {missingOnly.length === 0 && <span className="muted-cell">No missing skills for this job.</span>}
              {missingOnly.map((skill) => <Badge className="badge-danger" key={skill}>{skill}</Badge>)}
            </CardContent>
          </Card>

          {jobCount > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Common across recommended jobs</CardTitle>
                <CardDescription>
                  How many of the {jobCount} recommended sample jobs list each skill you are missing. A small sample — not a market trend.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {acrossJobs.length === 0 ? (
                  <p className="muted-cell">No missing skills across the recommended jobs.</p>
                ) : (
                  <table className="data-table compact">
                    <thead><tr><th scope="col">Skill</th><th scope="col">Jobs listing it</th></tr></thead>
                    <tbody>
                      {acrossJobs.map((row) => (
                        <tr key={row.skill}><td>{row.skill}</td><td>{row.count} of {jobCount}</td></tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </CardContent>
            </Card>
          )}

          <div className="form-actions wrap">
            <Link to={`/app/roadmap?analysis=${selected!.id}`}><Button>Plan learning (optional AI roadmap)</Button></Link>
            <Link to={`/app/analysis/${selected!.id}`}><Button variant="outline">Open full analysis</Button></Link>
          </div>
        </>
      )}
    </div>
  );
}
