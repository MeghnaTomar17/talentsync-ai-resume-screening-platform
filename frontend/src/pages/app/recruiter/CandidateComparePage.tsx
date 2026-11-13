import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { formatScore } from '@/lib/candidates';
import { compareCandidates } from '@/services/recruiterService';
import type { Coverage, ScreeningCandidate } from '@/types/api';

const coverageText: Record<Coverage, string> = { matched: '✓ Found', partial: '≈ Related', missing: '✗ Not found' };

const rows: [string, (c: ScreeningCandidate) => string][] = [
  ['Rank', (c) => (c.rank ? String(c.rank) : '—')],
  ['Overall score', (c) => formatScore(c.ats_score)],
  ['Semantic similarity', (c) => formatScore(c.semantic_score)],
  ['Required-skill overlap', (c) => formatScore(c.skill_overlap_score)],
  ['Resume quality', (c) => formatScore(c.quality_score)],
  ['Preferred skills found', (c) => `${c.preferred_matched.length} of ${c.preferred_matched.length + c.preferred_missing.length}`],
  ['Extraction', (c) => `${c.extraction_status === 'partial' ? 'Partial text' : 'Text extracted'}${c.ocr_used ? ' · OCR' : ''}`],
  ['Warnings', (c) => (c.warnings.length ? c.warnings.join(' ') : 'None')],
  ['Scoring version', (c) => `${c.scoring_version ?? '—'}${c.stale ? ' (needs re-score)' : ''}`],
];

export function CandidateComparePage() {
  const { jobId = '' } = useParams();
  const [params] = useSearchParams();
  const ids = (params.get('ids') ?? '').split(',').filter(Boolean);
  const query = useQuery({ enabled: ids.length >= 2, queryKey: ['compare-candidates', jobId, ids], queryFn: () => compareCandidates(jobId, ids) });

  if (ids.length < 2) return <EmptyState title="Choose candidates" description="Select 2 to 4 parsed candidates in the ranking to compare them." />;
  if (query.isLoading) return <Skeleton className="skeleton-card tall" />;
  if (query.isError || !query.data) {
    return <EmptyState title="Could not compare" description={query.error instanceof Error ? query.error.message : 'Try again.'} />;
  }
  const data = query.data;

  const coverageTable = (title: string, skills: string[], coverage: Record<string, Record<string, Coverage>>, note: string) => (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle><CardDescription>{note}</CardDescription></CardHeader>
      <CardContent>
        {skills.length === 0 ? (
          <p className="muted-cell">None set for this job.</p>
        ) : (
          <div className="table-wrap">
            <table className="data-table compare-table" aria-label={title}>
              <thead>
                <tr><th scope="col">Skill</th>{data.candidates.map((c) => <th key={c.id} scope="col">{c.label}</th>)}</tr>
              </thead>
              <tbody>
                {skills.map((skill) => (
                  <tr key={skill}>
                    <th scope="row">{skill}</th>
                    {data.candidates.map((c) => {
                      const value = coverage[skill]?.[c.id] ?? 'missing';
                      return <td className={`coverage-${value}`} key={c.id}>{coverageText[value]}</td>;
                    })}
                  </tr>
                ))}
                <tr>
                  <th scope="row">Total found</th>
                  {data.candidates.map((c) => (
                    <td key={c.id}><strong>{skills.filter((s) => coverage[s]?.[c.id] === 'matched').length} of {skills.length}</strong></td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  );

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Candidate comparison</span>
          <h1>Side by side</h1>
          <p>The same criteria for every candidate. Scores support, not replace, your judgement.</p>
        </div>
        <Link to={`/app/jobs/${jobId}`}><Button variant="outline">Back to ranking</Button></Link>
      </section>

      {data.warnings.length > 0 && (
        <div className="notice" role="note"><ul className="notice-list">{data.warnings.map((w) => <li key={w}>{w}</li>)}</ul></div>
      )}

      <Card>
        <CardHeader><CardTitle>Scores and extraction</CardTitle></CardHeader>
        <CardContent>
          <div className="table-wrap">
            <table className="data-table compare-table" aria-label="Scores and extraction">
              <thead>
                <tr>
                  <th scope="col">Criterion</th>
                  {data.candidates.map((c) => (
                    <th key={c.id} scope="col"><Link className="table-link" to={`/app/jobs/${jobId}/candidates/${c.id}`}>{c.label}</Link></th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map(([label, value]) => (
                  <tr key={label}><th scope="row">{label}</th>{data.candidates.map((c) => <td key={c.id}>{value(c)}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      {coverageTable('Required skills', data.required_skills, data.required_coverage, '≈ Related means a closely related skill was found instead.')}
      {coverageTable('Preferred skills', data.preferred_skills, data.preferred_coverage, 'Shown for context; not part of the score.')}
    </div>
  );
}
