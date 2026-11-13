import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileText, Pencil } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { Input } from '@/components/ui/Input';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/hooks/useToast';
import {
  createAnalysis,
  deleteResume,
  downloadResumeVersion,
  getResume,
  getResumeVersion,
  listResumes,
  renameResume,
  uploadResumeVersion,
} from '@/services/resumeService';
import type { Resume, ResumeVersion } from '@/types/api';
import { formatDate } from '@/utils/download';

function errorText(e: unknown, fallback: string) {
  return e instanceof Error ? e.message : fallback;
}

function ExtractionBadges({ version }: { version: ResumeVersion }) {
  const meta = version.extraction_metadata;
  return (
    <div className="badge-row">
      <Badge className={version.parse_status === 'ok' ? 'badge-success' : 'badge-warning'}>
        {version.parse_status === 'ok' ? 'Text extracted' : 'Partially extracted'}
      </Badge>
      {meta.ocr_used && <Badge className="badge-warning">Read with OCR</Badge>}
      {meta.quality_indicator != null && <Badge>Quality indicator {meta.quality_indicator}/100</Badge>}
    </div>
  );
}

function ExtractedText({ resumeId, version }: { resumeId: string; version: number }) {
  const query = useQuery({
    queryKey: ['resume-version', resumeId, version],
    queryFn: () => getResumeVersion(resumeId, version),
  });
  if (query.isLoading) return <Skeleton className="skeleton-card" />;
  if (query.isError) return <p className="field-error">Could not load the extracted text.</p>;
  return (
    <pre className="extracted-text" aria-label={`Extracted text of version ${version}`}>
      {query.data?.extracted_text}
    </pre>
  );
}

function VersionList({ resume, onAnalyze, analyzing }: { resume: Resume; onAnalyze: (v: number) => void; analyzing: boolean }) {
  const { showToast } = useToast();
  const [textFor, setTextFor] = useState<number | null>(null);
  const query = useQuery({ queryKey: ['resume', resume.id], queryFn: () => getResume(resume.id) });
  if (query.isLoading) return <Skeleton className="skeleton-card" />;
  if (query.isError || !query.data) return <p className="field-error">Could not load the versions.</p>;
  const versions = [...query.data.versions].reverse();
  return (
    <div className="version-list">
      {versions.map((version) => (
        <div className="version-row" key={version.version_number}>
          <div>
            <strong>Version {version.version_number}</strong>
            <span className="muted-cell">
              {' '}· {version.original_filename} · {formatDate(version.created_at)} · {version.extraction_metadata.page_count ?? '?'} page(s),{' '}
              {version.extraction_metadata.word_count ?? '?'} words
            </span>
            <ExtractionBadges version={version} />
          </div>
          <div className="actions-cell">
            <Button disabled={analyzing} onClick={() => onAnalyze(version.version_number)} size="sm" variant="outline">
              Analyze
            </Button>
            <Button
              aria-label={`Download version ${version.version_number} PDF`}
              onClick={() =>
                downloadResumeVersion(resume.id, version.version_number).catch((e) => showToast(errorText(e, 'Download failed'), 'error'))
              }
              size="sm"
              variant="ghost"
            >
              <Download size={16} /> PDF
            </Button>
            <Button
              onClick={() => setTextFor(textFor === version.version_number ? null : version.version_number)}
              size="sm"
              variant="ghost"
            >
              {textFor === version.version_number ? 'Hide text' : 'Text'}
            </Button>
          </div>
          {textFor === version.version_number && <ExtractedText resumeId={resume.id} version={version.version_number} />}
        </div>
      ))}
    </div>
  );
}

function ResumeRow({ resume }: { resume: Resume }) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [showVersions, setShowVersions] = useState(false);
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(resume.display_name);
  const navigate = useNavigate();
  const latest = resume.latest_version;
  const meta = latest.extraction_metadata;
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['resumes'] });
    queryClient.invalidateQueries({ queryKey: ['resume', resume.id] });
    queryClient.invalidateQueries({ queryKey: ['analyses'] });
  };

  const remove = useMutation({
    mutationFn: () => deleteResume(resume.id),
    onSuccess: () => { refresh(); showToast('Resume and its analyses deleted.'); },
    onError: (e) => showToast(errorText(e, 'Delete failed'), 'error'),
  });
  const newVersion = useMutation({
    mutationFn: (file: File) => uploadResumeVersion(resume.id, file),
    onSuccess: (updated) => { refresh(); showToast(`Version ${updated.version_count} uploaded.`); },
    onError: (e) => showToast(errorText(e, 'Upload failed'), 'error'),
  });
  const analyze = useMutation({
    mutationFn: (version?: number) => createAnalysis(resume.id, undefined, version),
    onSuccess: (analysis) => { refresh(); navigate(`/app/analysis/${analysis.id}`); },
    onError: (e) => showToast(errorText(e, 'Analysis failed'), 'error'),
  });
  const rename = useMutation({
    mutationFn: () => renameResume(resume.id, name.trim()),
    onSuccess: () => { refresh(); setEditing(false); showToast('Resume renamed.'); },
    onError: (e) => showToast(errorText(e, 'Rename failed'), 'error'),
  });

  return (
    <Card>
      <CardHeader>
        {editing ? (
          <form
            className="inline-form"
            onSubmit={(event) => {
              event.preventDefault();
              if (name.trim()) rename.mutate();
            }}
          >
            <label className="sr-only" htmlFor={`name-${resume.id}`}>Resume name</label>
            <Input id={`name-${resume.id}`} maxLength={255} onChange={(e) => setName(e.target.value)} value={name} />
            <Button disabled={!name.trim() || rename.isPending} size="sm" type="submit">Save</Button>
            <Button onClick={() => { setEditing(false); setName(resume.display_name); }} size="sm" type="button" variant="ghost">
              Cancel
            </Button>
          </form>
        ) : (
          <div className="card-title-row">
            <CardTitle>{resume.display_name}</CardTitle>
            <Button aria-label={`Rename ${resume.display_name}`} onClick={() => setEditing(true)} size="icon" variant="ghost">
              <Pencil size={16} />
            </Button>
          </div>
        )}
        <CardDescription>
          Version {latest.version_number} of {resume.version_count} · uploaded {formatDate(latest.created_at)} ·{' '}
          {meta.page_count ?? '?'} page(s), {meta.word_count ?? '?'} words · parser {meta.parser_used}
        </CardDescription>
      </CardHeader>
      <CardContent className="form-stack">
        <ExtractionBadges version={latest} />
        {(meta.warnings?.length ?? 0) > 0 && (
          <ul className="notice-list">{meta.warnings?.map((w) => <li key={w}>{w}</li>)}</ul>
        )}
        <div className="form-actions wrap">
          <Button disabled={analyze.isPending} onClick={() => analyze.mutate(undefined)} size="sm">
            {analyze.isPending ? 'Analyzing…' : 'Analyze latest version'}
          </Button>
          <Link to={`/app/upload?resume=${resume.id}`}>
            <Button size="sm" variant="outline">Analyze against a job…</Button>
          </Link>
          <Button disabled={newVersion.isPending} onClick={() => inputRef.current?.click()} size="sm" variant="outline">
            {newVersion.isPending ? 'Uploading…' : 'Upload new version'}
          </Button>
          <input
            accept="application/pdf,.pdf"
            aria-label={`Upload a new version of ${resume.display_name}`}
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) newVersion.mutate(file);
              event.target.value = '';
            }}
            ref={inputRef}
            type="file"
          />
          <Button aria-expanded={showVersions} onClick={() => setShowVersions((v) => !v)} size="sm" variant="ghost">
            {showVersions ? 'Hide versions' : `Versions (${resume.version_count})`}
          </Button>
          <ConfirmButton
            disabled={remove.isPending}
            onConfirm={() => remove.mutate()}
            question="Delete this resume, all versions and analyses?"
          >
            Delete
          </ConfirmButton>
        </div>
        {showVersions && <VersionList analyzing={analyze.isPending} onAnalyze={(v) => analyze.mutate(v)} resume={resume} />}
      </CardContent>
    </Card>
  );
}

export function MyResumesPage() {
  const query = useQuery({ queryKey: ['resumes'], queryFn: listResumes });

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">My resumes</span>
          <h1>Resume library</h1>
          <p>Files are stored privately and only visible to you. Deleting a resume removes its file, text and analyses.</p>
        </div>
        <Link to="/app/upload"><Button>Upload resume</Button></Link>
      </section>
      {query.isLoading && <Skeleton className="skeleton-card" />}
      {query.isError && <EmptyState title="Could not load resumes" description="Reload the page to try again." />}
      {query.data?.length === 0 && (
        <EmptyState icon={<FileText size={30} />} title="No resumes yet" description="Upload a PDF resume to get started." />
      )}
      {query.data?.map((resume) => <ResumeRow key={resume.id} resume={resume} />)}
    </div>
  );
}
