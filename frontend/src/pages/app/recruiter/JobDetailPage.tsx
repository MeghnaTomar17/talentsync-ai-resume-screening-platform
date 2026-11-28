import { useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, Pencil, RefreshCw, UploadCloud } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { Input } from '@/components/ui/Input';
import { Progress } from '@/components/ui/Progress';
import { Skeleton } from '@/components/ui/Skeleton';
import { JobStatusBadge } from '@/components/recruiter/JobStatusBadge';
import { useToast } from '@/hooks/useToast';
import { filterAndSort, formatScore, type CandidateFilter, type CandidateSort } from '@/lib/candidates';
import {
  deleteJob,
  exportJobCsv,
  getJob,
  getJobAnalytics,
  listCandidates,
  removeCandidate,
  rescoreJob,
  retryCandidate,
  setJobStatus,
  uploadCandidates,
} from '@/services/recruiterService';
import type { BatchUploadResult, Job, JobStatus, ScreeningCandidate } from '@/types/api';

const MAX_FILES = 20;
const MAX_COMPARE = 4;
type Tab = 'candidates' | 'analytics' | 'details';

function errorText(e: unknown, fallback: string) {
  return e instanceof Error ? e.message : fallback;
}

export function JobDetailPage() {
  const { jobId = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const tab = (params.get('tab') as Tab) || 'candidates';
  const job = useQuery({ queryKey: ['job', jobId], queryFn: () => getJob(jobId) });

  if (job.isLoading) return <Skeleton className="skeleton-card tall" />;
  if (job.isError || !job.data) return <EmptyState title="Job not found" description="It may have been deleted, or it belongs to another account." />;

  return (
    <div className="page-stack">
      <JobHeader job={job.data} />
      <div aria-label="Job sections" className="segmented" role="tablist">
        {(['candidates', 'analytics', 'details'] as Tab[]).map((t) => (
          <button
            aria-selected={tab === t}
            className={tab === t ? 'segment active' : 'segment'}
            key={t}
            onClick={() => setParams(t === 'candidates' ? {} : { tab: t }, { replace: true })}
            role="tab"
            type="button"
          >
            {t === 'candidates' ? `Candidates (${job.data.candidate_count})` : t === 'analytics' ? 'Analytics' : 'Job details'}
          </button>
        ))}
      </div>
      {tab === 'candidates' && <CandidatesTab job={job.data} />}
      {tab === 'analytics' && <AnalyticsTab job={job.data} />}
      {tab === 'details' && <DetailsTab job={job.data} />}
    </div>
  );
}

function JobHeader({ job }: { job: Job }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { showToast } = useToast();
  const status = useMutation({
    mutationFn: (next: JobStatus) => setJobStatus(job.id, next),
    onSuccess: (updated) => {
      queryClient.setQueryData(['job', job.id], updated);
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      showToast(`Job ${updated.status}.`);
    },
    onError: (e) => showToast(errorText(e, 'Could not change the status'), 'error'),
  });
  const remove = useMutation({
    mutationFn: () => deleteJob(job.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      showToast('Job and its screening data deleted.');
      navigate('/app/jobs', { replace: true });
    },
    onError: (e) => showToast(errorText(e, 'Delete failed'), 'error'),
  });
  const actions: { to: JobStatus; label: string }[] =
    job.status === 'draft' ? [{ to: 'open', label: 'Publish' }, { to: 'closed', label: 'Close' }]
    : job.status === 'open' ? [{ to: 'paused', label: 'Pause' }, { to: 'closed', label: 'Close' }]
    : job.status === 'paused' ? [{ to: 'open', label: 'Resume' }, { to: 'closed', label: 'Close' }]
    : [{ to: 'open', label: 'Reopen' }];

  return (
    <section className="page-heading">
      <div>
        <span className="section-kicker">Job</span>
        <h1>{job.title}</h1>
        <p>
          <JobStatusBadge status={job.status} />{' '}
          {[job.organization, job.location, job.work_mode, job.role_level].filter(Boolean).join(' · ')}
        </p>
      </div>
      <div className="heading-actions">
        {actions.map((a) => (
          <Button disabled={status.isPending} key={a.to} onClick={() => status.mutate(a.to)} size="sm" variant={a.to === 'open' ? 'primary' : 'outline'}>
            {a.label}
          </Button>
        ))}
        {job.status !== 'closed' && (
          <Link to={`/app/jobs/${job.id}/edit`}><Button size="sm" variant="outline"><Pencil size={14} /> Edit</Button></Link>
        )}
        <Button
          disabled={job.candidate_count === 0}
          onClick={() => exportJobCsv(job.id).catch((e) => showToast(errorText(e, 'Export failed'), 'error'))}
          size="sm"
          variant="outline"
        >
          <Download size={14} /> Export CSV
        </Button>
        <ConfirmButton disabled={remove.isPending} onConfirm={() => remove.mutate()} question="Delete this job and all its candidates?">
          Delete
        </ConfirmButton>
      </div>
    </section>
  );
}

function UploadPanel({ job }: { job: Job }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [files, setFiles] = useState<File[]>([]);
  const [error, setError] = useState('');
  const [progress, setProgress] = useState(0);
  const [result, setResult] = useState<BatchUploadResult | null>(null);

  const upload = useMutation({
    mutationFn: () => uploadCandidates(job.id, files, (p) => setProgress(Math.min(90, p))),
    onSuccess: (data) => {
      setProgress(100);
      setResult(data);
      setFiles([]);
      queryClient.invalidateQueries({ queryKey: ['candidates', job.id] });
      queryClient.invalidateQueries({ queryKey: ['job', job.id] });
      queryClient.invalidateQueries({ queryKey: ['analytics', job.id] });
      queryClient.invalidateQueries({ queryKey: ['screenings'] });
      const b = data.batch;
      showToast(`${b.parsed_count} parsed, ${b.failed_count} failed, ${b.duplicate_count} duplicate.`, b.failed_count ? 'error' : 'success');
    },
    onError: (e) => {
      setProgress(0);
      showToast(errorText(e, 'Upload failed'), 'error');
    },
  });

  function select(list?: FileList | null) {
    setError('');
    setResult(null);
    if (!list) return;
    const picked = Array.from(list);
    const pdfs = picked.filter((f) => f.type === 'application/pdf' || f.name.toLowerCase().endsWith('.pdf'));
    const messages = [];
    if (pdfs.length !== picked.length) messages.push('Only PDF files are accepted; other files were left out.');
    if (pdfs.length > MAX_FILES) messages.push(`Upload at most ${MAX_FILES} files at a time; the first ${MAX_FILES} were kept.`);
    setError(messages.join(' '));
    setFiles(pdfs.slice(0, MAX_FILES));
  }

  if (job.status === 'closed') {
    return <p className="muted-note">This job is closed. Reopen it to screen more resumes.</p>;
  }

  return (
    <Card>
      <CardContent className="form-stack">
        <div
          className="upload-dropzone compact"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            select(e.dataTransfer.files);
          }}
        >
          <UploadCloud size={30} />
          <h2>Add candidate resumes</h2>
          <p>{files.length ? `${files.length} PDF(s) selected` : `Up to ${MAX_FILES} PDFs per upload · 5 MB and 10 pages each. Each file is processed on its own.`}</p>
          <input accept="application/pdf,.pdf" aria-label="Choose candidate resume PDFs" hidden multiple onChange={(e) => { select(e.target.files); e.target.value = ''; }} ref={inputRef} type="file" />
          <div className="form-actions center">
            <Button onClick={() => inputRef.current?.click()} type="button" variant="outline">Choose files</Button>
            <Button disabled={files.length === 0 || upload.isPending} onClick={() => upload.mutate()} type="button">
              {upload.isPending ? 'Processing…' : `Upload and screen${files.length ? ` (${files.length})` : ''}`}
            </Button>
          </div>
        </div>
        {error && <p className="field-error">{error}</p>}
        {upload.isPending && (
          <div aria-live="polite">
            <Progress label="Upload progress" value={progress} />
            <p className="muted-note">Uploading, parsing and scoring {files.length} file(s)…</p>
          </div>
        )}
        {result && (
          <div aria-live="polite" className="batch-result">
            <strong>Upload results</strong>
            <ul className="file-status-list">
              {result.files.map((f, i) => (
                <li key={`${f.label}-${i}`}>
                  <Badge className={f.status === 'parsed' ? 'badge-success' : f.status === 'failed' ? 'badge-danger' : 'badge-warning'}>
                    {f.status}
                  </Badge>
                  <span>{f.label}</span>
                  {f.message && <span className="muted-cell">{f.message}</span>}
                  {f.warnings.length > 0 && <span className="muted-cell">{f.warnings.join(' ')}</span>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function RetryButton({ job, candidate }: { job: Job; candidate: ScreeningCandidate }) {
  const inputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const retry = useMutation({
    mutationFn: (file: File) => retryCandidate(job.id, candidate.id, file),
    onSuccess: (r) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', job.id] });
      queryClient.invalidateQueries({ queryKey: ['job', job.id] });
      showToast(r.status === 'parsed' ? 'File parsed and scored.' : r.message || `Retry ${r.status}`, r.status === 'parsed' ? 'success' : 'error');
    },
    onError: (e) => showToast(errorText(e, 'Retry failed'), 'error'),
  });
  if (job.status === 'closed') return null;
  return (
    <>
      <Button disabled={retry.isPending} onClick={() => inputRef.current?.click()} size="sm" variant="outline">
        {retry.isPending ? 'Retrying…' : 'Retry with file…'}
      </Button>
      <input accept="application/pdf,.pdf" aria-label={`Replacement file for ${candidate.label}`} hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) retry.mutate(f); e.target.value = ''; }} ref={inputRef} type="file" />
    </>
  );
}

function CandidatesTab({ job }: { job: Job }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const list = useQuery({ queryKey: ['candidates', job.id], queryFn: () => listCandidates(job.id) });
  const [filter, setFilter] = useState<CandidateFilter>({ text: '', status: 'all', skill: '', minScore: 0 });
  const [sort, setSort] = useState<CandidateSort>('rank');
  const [chosen, setChosen] = useState<string[]>([]);

  const rescore = useMutation({
    mutationFn: () => rescoreJob(job.id),
    onSuccess: (data) => {
      queryClient.setQueryData(['candidates', job.id], data);
      queryClient.invalidateQueries({ queryKey: ['job', job.id] });
      queryClient.invalidateQueries({ queryKey: ['analytics', job.id] });
      showToast('Candidates re-scored against the current requirements.');
    },
    onError: (e) => showToast(errorText(e, 'Re-score failed'), 'error'),
  });
  const remove = useMutation({
    mutationFn: (id: string) => removeCandidate(job.id, id),
    onSuccess: (_, id) => {
      setChosen((c) => c.filter((x) => x !== id));
      queryClient.invalidateQueries({ queryKey: ['candidates', job.id] });
      queryClient.invalidateQueries({ queryKey: ['job', job.id] });
      queryClient.invalidateQueries({ queryKey: ['analytics', job.id] });
      showToast('Candidate removed.');
    },
    onError: (e) => showToast(errorText(e, 'Remove failed'), 'error'),
  });

  const all = list.data?.candidates ?? [];
  const rows = filterAndSort(all, filter, sort);
  const toggle = (id: string) =>
    setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : c.length >= MAX_COMPARE ? c : [...c, id]));

  return (
    <div className="page-stack">
      <UploadPanel job={job} />

      {job.stale_count > 0 && (
        <div className="notice" role="status">
          <p>
            {job.stale_count} candidate(s) were scored before the requirements last changed. Their scores are shown unchanged until you re-score.
          </p>
          <Button disabled={rescore.isPending} onClick={() => rescore.mutate()} size="sm">
            <RefreshCw size={14} /> {rescore.isPending ? 'Re-scoring…' : 'Re-score all'}
          </Button>
        </div>
      )}

      {list.isLoading && <Skeleton className="skeleton-card" />}
      {list.isError && <EmptyState title="Could not load candidates" description="Reload the page to try again." />}
      {list.data && all.length === 0 && <EmptyState title="No candidates yet" description="Upload resumes above to rank them for this job." />}

      {all.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Ranking</CardTitle>
            <CardDescription>
              {list.data?.note} Ties: {list.data?.tie_break}. Filters only hide rows; ranks do not change.
            </CardDescription>
          </CardHeader>
          <CardContent className="form-stack">
            <div className="filter-bar">
              <label className="field-label">
                Search file name
                <Input onChange={(e) => setFilter({ ...filter, text: e.target.value })} value={filter.text} />
              </label>
              <label className="field-label">
                Has skill
                <Input onChange={(e) => setFilter({ ...filter, skill: e.target.value })} placeholder="e.g. Python" value={filter.skill} />
              </label>
              <label className="field-label">
                Status
                <select className="select" onChange={(e) => setFilter({ ...filter, status: e.target.value as CandidateFilter['status'] })} value={filter.status}>
                  <option value="all">All</option>
                  <option value="parsed">Parsed</option>
                  <option value="failed">Failed</option>
                  <option value="warnings">With extraction warnings</option>
                </select>
              </label>
              <label className="field-label">
                Minimum score
                <Input max={100} min={0} onChange={(e) => setFilter({ ...filter, minScore: Number(e.target.value) || 0 })} type="number" value={filter.minScore || ''} />
              </label>
              <label className="field-label">
                Sort by
                <select className="select" onChange={(e) => setSort(e.target.value as CandidateSort)} value={sort}>
                  <option value="rank">Rank</option>
                  <option value="ats">Overall score</option>
                  <option value="skills">Skill overlap</option>
                  <option value="semantic">Semantic</option>
                  <option value="quality">Resume quality</option>
                  <option value="name">File name</option>
                </select>
              </label>
            </div>
            <div className="toolbar">
              <span className="muted-cell">Showing {rows.length} of {all.length}</span>
              <Button
                disabled={chosen.length < 2}
                onClick={() => navigate(`/app/jobs/${job.id}/compare?ids=${chosen.join(',')}`)}
                size="sm"
              >
                Compare selected ({chosen.length}/{MAX_COMPARE})
              </Button>
            </div>
            <div className="table-wrap">
              <table className="data-table" aria-label="Candidate ranking">
                <thead>
                  <tr>
                    <th scope="col"><span className="sr-only">Select</span></th>
                    <th scope="col">Rank</th>
                    <th scope="col">Candidate</th>
                    <th scope="col" title="Overall ATS score (0-100)">Score</th>
                    <th scope="col" title="Similarity between resume and job text">Semantic</th>
                    <th scope="col" title="Share of required skills found">Skills</th>
                    <th scope="col" title="Resume structure and quality signal">Quality</th>
                    <th scope="col">Required skills</th>
                    <th scope="col"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((c) => (
                    <tr className={c.parse_status === 'failed' ? 'row-failed' : undefined} key={c.id}>
                      <td>
                        {c.parse_status === 'parsed' && (
                          <input
                            aria-label={`Select ${c.label} for comparison`}
                            checked={chosen.includes(c.id)}
                            disabled={!chosen.includes(c.id) && chosen.length >= MAX_COMPARE}
                            onChange={() => toggle(c.id)}
                            type="checkbox"
                          />
                        )}
                      </td>
                      <td>{c.rank ?? '—'}</td>
                      <td>
                        <Link className="table-link" to={`/app/jobs/${job.id}/candidates/${c.id}`}>{c.label}</Link>
                        <div className="badge-row tight">
                          {c.parse_status === 'failed' && <Badge className="badge-danger">Failed: {c.error_code}</Badge>}
                          {c.extraction_status === 'partial' && <Badge className="badge-warning">Partial text</Badge>}
                          {c.ocr_used && <Badge className="badge-warning">OCR</Badge>}
                          {c.warnings.length > 0 && <Badge className="badge-warning" title={c.warnings.join(' ')}>{c.warnings.length} warning(s)</Badge>}
                          {c.stale && <Badge className="badge-muted">Needs re-score</Badge>}
                        </div>
                        {c.parse_status === 'failed' && <div className="muted-cell">{c.error_message}</div>}
                      </td>
                      <td><strong>{formatScore(c.ats_score)}</strong></td>
                      <td>{formatScore(c.semantic_score)}</td>
                      <td>{formatScore(c.skill_overlap_score)}</td>
                      <td>{formatScore(c.quality_score)}</td>
                      <td className="muted-cell">
                        {c.parse_status === 'parsed'
                          ? `${c.matched_skills.length} matched · ${c.partial_matches.length} related · ${c.missing_skills.length - c.partial_matches.length} missing`
                          : '—'}
                        {c.preferred_matched.length > 0 && <div>Preferred: {c.preferred_matched.join(', ')}</div>}
                      </td>
                      <td className="actions-cell">
                        {c.parse_status === 'failed' && <RetryButton candidate={c} job={job} />}
                        <ConfirmButton confirmLabel="Remove" disabled={remove.isPending} onConfirm={() => remove.mutate(c.id)} question="Remove this candidate and their file?">
                          Remove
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

function SkillTable({ title, stats, total }: { title: string; stats: { skill: string; count: number; share: number }[]; total: number }) {
  return (
    <Card>
      <CardHeader><CardTitle>{title}</CardTitle></CardHeader>
      <CardContent>
        {stats.length === 0 ? (
          <p className="muted-cell">{total === 0 ? 'Not available: no parsed resumes yet.' : 'None.'}</p>
        ) : (
          <table className="data-table compact">
            <thead><tr><th scope="col">Skill</th><th scope="col">Candidates</th><th scope="col">Share</th></tr></thead>
            <tbody>
              {stats.map((s) => (
                <tr key={s.skill}><td>{s.skill}</td><td>{s.count} of {total}</td><td>{Math.round(s.share * 100)}%</td></tr>
              ))}
            </tbody>
          </table>
        )}
      </CardContent>
    </Card>
  );
}

function AnalyticsTab({ job }: { job: Job }) {
  const stats = useQuery({ queryKey: ['analytics', job.id], queryFn: () => getJobAnalytics(job.id) });
  if (stats.isLoading) return <Skeleton className="skeleton-card" />;
  if (stats.isError || !stats.data) return <EmptyState title="Could not load analytics" description="Reload the page to try again." />;
  const a = stats.data;
  const fmt = (v?: number | null) => (v == null ? 'Not available' : Math.round(v).toString());
  return (
    <div className="page-stack">
      <p className="muted-note">{a.sample_size_note}</p>
      <div className="metric-grid">
        <Card><CardHeader><CardDescription>Resumes uploaded</CardDescription><CardTitle>{a.candidates_total}</CardTitle></CardHeader></Card>
        <Card><CardHeader><CardDescription>Parsed / failed</CardDescription><CardTitle>{a.parsed} / {a.failed}</CardTitle></CardHeader></Card>
        <Card><CardHeader><CardDescription>Average score</CardDescription><CardTitle>{fmt(a.average_ats_score)}</CardTitle></CardHeader></Card>
        <Card><CardHeader><CardDescription>Median score</CardDescription><CardTitle>{fmt(a.median_ats_score)}</CardTitle></CardHeader></Card>
      </div>
      {a.stale > 0 && <p className="muted-note">{a.stale} score(s) predate the latest requirements; re-score for current figures.</p>}
      <Card>
        <CardHeader>
          <CardTitle>Score distribution</CardTitle>
          <CardDescription>Number of parsed candidates in each overall-score range.</CardDescription>
        </CardHeader>
        <CardContent>
          {a.parsed === 0 ? (
            <p className="muted-cell">Not available: no parsed resumes yet.</p>
          ) : (
            <>
              <div aria-hidden="true" className="chart-wrap">
                <ResponsiveContainer height={220} width="100%">
                  <BarChart accessibilityLayer={false} data={a.score_distribution}>
                    <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
                    <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#2563eb" radius={4} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <table className="sr-only">
                <caption>Score distribution</caption>
                <tbody>{a.score_distribution.map((b) => <tr key={b.range}><th scope="row">{b.range}</th><td>{b.count}</td></tr>)}</tbody>
              </table>
            </>
          )}
        </CardContent>
      </Card>
      <SkillTable stats={a.required_skill_coverage} title="Required-skill coverage" total={a.parsed} />
      <div className="analysis-grid">
        <SkillTable stats={a.common_matched_skills} title="Most common matched skills" total={a.parsed} />
        <SkillTable stats={a.common_missing_skills} title="Most common missing skills" total={a.parsed} />
      </div>
      {Object.keys(a.failure_reasons).length > 0 && (
        <Card>
          <CardHeader><CardTitle>Why files failed</CardTitle></CardHeader>
          <CardContent className="badge-row">
            {Object.entries(a.failure_reasons).map(([code, n]) => <Badge key={code}>{code}: {n}</Badge>)}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function DetailsTab({ job }: { job: Job }) {
  const experience =
    job.min_experience_years == null && job.max_experience_years == null
      ? 'Not specified'
      : `${job.min_experience_years ?? 0}${job.max_experience_years != null ? `–${job.max_experience_years}` : '+'} years (context only, not scored)`;
  return (
    <div className="analysis-grid">
      <Card>
        <CardHeader><CardTitle>Requirements</CardTitle><CardDescription>Version {job.requirements_version}</CardDescription></CardHeader>
        <CardContent className="form-stack">
          <div>
            <strong className="label-small">Required skills (scored)</strong>
            <div className="badge-row">
              {job.required_skills.length === 0 && <span className="muted-cell">None set — skills detected in the description are used.</span>}
              {job.required_skills.map((s) => <Badge key={s}>{s}</Badge>)}
            </div>
          </div>
          <div>
            <strong className="label-small">Preferred skills (shown, not scored)</strong>
            <div className="badge-row">
              {job.preferred_skills.length === 0 && <span className="muted-cell">None</span>}
              {job.preferred_skills.map((s) => <Badge key={s}>{s}</Badge>)}
            </div>
          </div>
          <p><strong className="label-small">Experience</strong>{experience}</p>
          {job.responsibilities.length > 0 && (
            <div>
              <strong className="label-small">Responsibilities</strong>
              <ul className="notice-list">{job.responsibilities.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          )}
          <p className="muted-cell">Created {new Date(job.created_at).toLocaleString()} · updated {new Date(job.updated_at).toLocaleString()}</p>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Description</CardTitle></CardHeader>
        <CardContent><p className="markdown-copy">{job.description || 'No description.'}</p></CardContent>
      </Card>
    </div>
  );
}
