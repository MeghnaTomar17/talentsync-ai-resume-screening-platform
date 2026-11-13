import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { History } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/hooks/useToast';
import { deleteAnalysis, listAnalyses } from '@/services/resumeService';

export function AnalysisHistoryPage() {
  const query = useQuery({ queryKey: ['analyses'], queryFn: listAnalyses });
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [chosen, setChosen] = useState<string[]>([]);
  function toggle(id: string) {
    setChosen((current) =>
      current.includes(id) ? current.filter((x) => x !== id) : [...current, id].slice(-2)
    );
  }
  const remove = useMutation({
    mutationFn: deleteAnalysis,
    onSuccess: (_, id) => {
      setChosen((current) => current.filter((x) => x !== id));
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      showToast('Analysis deleted.');
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Delete failed', 'error'),
  });

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Analysis history</span>
          <h1>Saved analyses</h1>
          <p>Each analysis keeps the resume version and the scoring/extractor versions that produced it.</p>
        </div>
      </section>
      {query.isLoading && <Skeleton className="skeleton-card" />}
      {query.isError && <EmptyState title="Could not load analyses" description="Reload the page to try again." />}
      {query.data?.length === 0 && (
        <EmptyState icon={<History size={30} />} title="No analyses yet" description="Analyze a resume to build your history." />
      )}
      {(query.data?.length ?? 0) > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>{query.data?.length} analyses</CardTitle>
            <CardDescription>Newest first. Select two analyses to compare them.</CardDescription>
            <div className="form-actions wrap">
              <Button
                disabled={chosen.length !== 2}
                onClick={() => navigate(`/app/compare?first=${chosen[0]}&second=${chosen[1]}`)}
                size="sm"
              >
                Compare selected ({chosen.length}/2)
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th scope="col"><span className="sr-only">Select</span></th>
                    <th scope="col">Date</th>
                    <th scope="col">Resume</th>
                    <th scope="col">Compared with</th>
                    <th scope="col">ATS score</th>
                    <th scope="col">Versions</th>
                    <th scope="col"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {query.data?.map((a) => (
                    <tr key={a.id}>
                      <td>
                        <input
                          aria-label={`Select analysis from ${new Date(a.created_at).toLocaleString()} for comparison`}
                          checked={chosen.includes(a.id)}
                          onChange={() => toggle(a.id)}
                          type="checkbox"
                        />
                      </td>
                      <td>{new Date(a.created_at).toLocaleString()}</td>
                      <td>{a.resume_name} (v{a.version_number})</td>
                      <td>{a.job_source === 'provided' ? a.job_title || 'Your job description' : `${a.job_title || '—'} (sample job)`}</td>
                      <td>{a.ats_score != null ? Math.round(a.ats_score) : '—'}</td>
                      <td className="muted-cell">{a.scoring_version} · extractor {a.extractor_version}</td>
                      <td className="actions-cell">
                        <Link to={`/app/analysis/${a.id}`}><Button size="sm" variant="outline">Open</Button></Link>
                        <ConfirmButton disabled={remove.isPending} onConfirm={() => remove.mutate(a.id)} question="Delete this analysis?">
                          Delete
                        </ConfirmButton>
                      </td>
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
