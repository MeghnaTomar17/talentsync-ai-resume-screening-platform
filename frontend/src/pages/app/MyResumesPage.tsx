import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { ConfirmButton } from '@/components/ui/ConfirmButton';
import { Skeleton } from '@/components/ui/Skeleton';
import { useToast } from '@/hooks/useToast';
import { createAnalysis, deleteResume, getResumeVersion, listResumes, uploadResumeVersion } from '@/services/resumeService';
import type { Resume } from '@/types/api';

function ResumeRow({ resume }: { resume: Resume }) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const [showText, setShowText] = useState(false);
  const navigate = useNavigate();
  const meta = resume.latest_version.extraction_metadata;
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['resumes'] });
    queryClient.invalidateQueries({ queryKey: ['analyses'] });
  };

  const remove = useMutation({
    mutationFn: () => deleteResume(resume.id),
    onSuccess: () => { refresh(); showToast('Resume and its analyses deleted.'); },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Delete failed', 'error'),
  });
  const newVersion = useMutation({
    mutationFn: (file: File) => uploadResumeVersion(resume.id, file),
    onSuccess: (updated) => { refresh(); showToast(`Version ${updated.version_count} uploaded.`); },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Upload failed', 'error'),
  });
  const analyze = useMutation({
    mutationFn: () => createAnalysis(resume.id),
    onSuccess: (analysis) => { refresh(); navigate(`/app/analysis/${analysis.id}`); },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Analysis failed', 'error'),
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle>{resume.display_name}</CardTitle>
        <CardDescription>
          Version {resume.latest_version.version_number} of {resume.version_count} · uploaded{' '}
          {new Date(resume.latest_version.created_at).toLocaleString()} · {meta.page_count ?? '?'} page(s),{' '}
          {meta.word_count ?? '?'} words · parser {meta.parser_used}
        </CardDescription>
      </CardHeader>
      <CardContent className="form-stack">
        <div className="badge-row">
          <Badge className={resume.latest_version.parse_status === 'ok' ? 'badge-success' : 'badge-warning'}>
            {resume.latest_version.parse_status === 'ok' ? 'Text extracted' : 'Partially extracted'}
          </Badge>
          {meta.ocr_used && <Badge className="badge-warning">Read with OCR</Badge>}
        </div>
        {(meta.warnings?.length ?? 0) > 0 && (
          <ul className="notice-list">{meta.warnings?.map((w) => <li key={w}>{w}</li>)}</ul>
        )}
        <div className="form-actions wrap">
          <Button disabled={analyze.isPending} onClick={() => analyze.mutate()} size="sm">
            {analyze.isPending ? 'Analyzing…' : 'Analyze latest version'}
          </Button>
          <Button disabled={newVersion.isPending} onClick={() => inputRef.current?.click()} size="sm" variant="outline">
            {newVersion.isPending ? 'Uploading…' : 'Upload new version'}
          </Button>
          <input
            accept="application/pdf,.pdf"
            hidden
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) newVersion.mutate(file);
              event.target.value = '';
            }}
            ref={inputRef}
            type="file"
          />
          <Button onClick={() => setShowText((v) => !v)} size="sm" variant="ghost">
            {showText ? 'Hide extracted text' : 'Show extracted text'}
          </Button>
          <ConfirmButton
            disabled={remove.isPending}
            onConfirm={() => remove.mutate()}
            question="Delete this resume, all versions and analyses?"
          >
            Delete
          </ConfirmButton>
        </div>
        {showText && <ExtractedText resumeId={resume.id} version={resume.latest_version.version_number} />}
      </CardContent>
    </Card>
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
    <pre className="extracted-text" aria-label="Extracted resume text">
      {query.data?.extracted_text}
    </pre>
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
