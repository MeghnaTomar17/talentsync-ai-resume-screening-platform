import { Link, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { compareAnalyses, listAnalyses } from '@/services/resumeService';
import type { AnalysisComparison, AnalysisSummary } from '@/types/api';
import { formatDate } from '@/utils/download';

const scoreLabels: [keyof AnalysisComparison['scores'], string][] = [
  ['ats_score', 'ATS score'],
  ['semantic_score', 'Semantic similarity'],
  ['skill_overlap_score', 'Skill overlap'],
  ['quality_score', 'Resume quality'],
];

function label(a: AnalysisSummary) {
  return `${new Date(a.created_at).toLocaleDateString()} · ${a.resume_name} v${a.version_number} · ${a.job_title || 'sample job match'}`;
}

function fmt(value?: number | null) {
  return value == null ? '—' : Math.round(value).toString();
}

function Change({ value }: { value?: number | null }) {
  if (value == null) return <span className="muted-cell">—</span>;
  const rounded = Math.round(value * 10) / 10;
  const cls = rounded > 0 ? 'delta up' : rounded < 0 ? 'delta down' : 'delta';
  return <span className={cls}>{rounded > 0 ? `+${rounded}` : rounded}</span>;
}

/** Compare two of the candidate's own saved analyses. */
export function AnalysisComparePage() {
  const [params, setParams] = useSearchParams();
  const first = params.get('first') ?? '';
  const second = params.get('second') ?? '';
  const list = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses });
  const ready = Boolean(first && second && first !== second);
  const comparison = useQuery({
    enabled: ready,
    queryKey: ['compare', first, second],
    queryFn: () => compareAnalyses(first, second),
  });

  function choose(key: 'first' | 'second', value: string) {
    const next = new URLSearchParams(params);
    next.set(key, value);
    setParams(next, { replace: true });
  }

  const data = comparison.data;
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Compare analyses</span>
          <h1>What changed?</h1>
          <p>Compare two saved analyses, for example two resume versions against the same job. The older analysis is shown first.</p>
        </div>
      </section>

      {list.isLoading && <Skeleton className="skeleton-card" />}
      {list.data && list.data.length < 2 && (
        <EmptyState title="Two analyses needed" description="Save at least two analyses to compare them." />
      )}
      {list.data && list.data.length >= 2 && (
        <Card>
          <CardContent className="compare-pickers">
            {(['first', 'second'] as const).map((key) => (
              <label className="field-label" key={key}>
                {key === 'first' ? 'Analysis A' : 'Analysis B'}
                <select className="select" onChange={(e) => choose(key, e.target.value)} value={key === 'first' ? first : second}>
                  <option value="">Choose an analysis…</option>
                  {list.data.map((a) => <option key={a.id} value={a.id}>{label(a)}</option>)}
                </select>
              </label>
            ))}
          </CardContent>
        </Card>
      )}
      {first && first === second && <p className="field-error">Choose two different analyses.</p>}
      {comparison.isLoading && <Skeleton className="skeleton-card" />}
      {comparison.isError && (
        <EmptyState title="Could not compare" description={comparison.error instanceof Error ? comparison.error.message : 'Try again.'} />
      )}

      {data && (
        <>
          {data.warnings.length > 0 && (
            <div className="notice" role="note">
              <ul className="notice-list">{data.warnings.map((w) => <li key={w}>{w}</li>)}</ul>
            </div>
          )}
          <Card>
            <CardHeader>
              <CardTitle>Scores</CardTitle>
              <CardDescription>
                A: {label(data.first)} ({formatDate(data.first.created_at)}) · B: {label(data.second)} ({formatDate(data.second.created_at)})
              </CardDescription>
            </CardHeader>
            <CardContent>
              <table className="data-table" aria-label="Score comparison">
                <thead>
                  <tr><th scope="col">Component</th><th scope="col">A</th><th scope="col">B</th><th scope="col">Change</th></tr>
                </thead>
                <tbody>
                  {scoreLabels.map(([key, text]) => (
                    <tr key={key}>
                      <th scope="row">{text}</th>
                      <td>{fmt(data.scores[key].first)}</td>
                      <td>{fmt(data.scores[key].second)}</td>
                      <td><Change value={data.scores[key].change} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="muted-note">
                Scoring versions: {data.first.scoring_version} / {data.second.scoring_version}.{' '}
                {data.comparable ? 'Same job and scoring version — changes reflect the resume.' : 'Not directly comparable — see the notes above.'}
              </p>
            </CardContent>
          </Card>
          <div className="analysis-grid">
            <Card>
              <CardHeader><CardTitle>Skills added in B</CardTitle></CardHeader>
              <CardContent className="badge-row">
                {data.skills_added.length === 0 && <span className="muted-cell">None</span>}
                {data.skills_added.map((s) => <Badge className="badge-success" key={s}>{s}</Badge>)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Skills no longer found in B</CardTitle></CardHeader>
              <CardContent className="badge-row">
                {data.skills_removed.length === 0 && <span className="muted-cell">None</span>}
                {data.skills_removed.map((s) => <Badge className="badge-warning" key={s}>{s}</Badge>)}
              </CardContent>
            </Card>
          </div>
          <div className="analysis-grid">
            <Card>
              <CardHeader><CardTitle>Missing in A</CardTitle><CardDescription>{data.missing_skills_first.length} skills</CardDescription></CardHeader>
              <CardContent className="badge-row">
                {data.missing_skills_first.map((s) => <Badge key={s}>{s}</Badge>)}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Missing in B</CardTitle><CardDescription>{data.missing_skills_second.length} skills</CardDescription></CardHeader>
              <CardContent className="badge-row">
                {data.missing_skills_second.map((s) => <Badge key={s}>{s}</Badge>)}
              </CardContent>
            </Card>
          </div>
          <div className="form-actions wrap">
            <Link to={`/app/analysis/${data.first.id}`}><Button variant="outline">Open A</Button></Link>
            <Link to={`/app/analysis/${data.second.id}`}><Button variant="outline">Open B</Button></Link>
          </div>
        </>
      )}
    </div>
  );
}
