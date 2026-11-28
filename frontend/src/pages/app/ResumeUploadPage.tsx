import { useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, UploadCloud } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { Progress } from '@/components/ui/Progress';
import { useToast } from '@/hooks/useToast';
import { createAnalysis, createResume, listResumes } from '@/services/resumeService';

export function ResumeUploadPage() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const { showToast } = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  const savedId = params.get('resume') ?? '';
  const resumes = useQuery({ queryKey: ['resumes'], queryFn: listResumes });
  const saved = resumes.data?.find((r) => r.id === savedId);

  const existing = useMutation({
    mutationFn: (resumeId: string) => createAnalysis(resumeId, { description: jobDescription, title: jobTitle }),
    onSuccess: (analysis) => {
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      showToast('Analysis saved.');
      navigate(`/app/analysis/${analysis.id}`);
    },
    onError: (failure) => showToast(failure instanceof Error ? failure.message : 'Analysis failed', 'error'),
  });

  const mutation = useMutation({
    mutationFn: async (selectedFile: File) => {
      setProgress(5);
      // Upload progress covers the first half; parsing and analysis the rest
      const resume = await createResume(selectedFile, (percent) => setProgress(Math.max(5, percent / 2)));
      setProgress(70);
      const analysis = await createAnalysis(resume.id, { description: jobDescription, title: jobTitle });
      setProgress(100);
      return { resume, analysis };
    },
    onSuccess: ({ analysis }) => {
      queryClient.invalidateQueries({ queryKey: ['resumes'] });
      queryClient.invalidateQueries({ queryKey: ['analyses'] });
      showToast('Resume saved and analyzed.');
      navigate(`/app/analysis/${analysis.id}`);
    },
    onError: (failure) => {
      setProgress(0);
      showToast(failure instanceof Error ? failure.message : 'Upload failed', 'error');
    },
  });

  function selectFile(nextFile?: File) {
    setError('');
    if (!nextFile) return;
    if (nextFile.type !== 'application/pdf' && !nextFile.name.toLowerCase().endsWith('.pdf')) {
      setError('Only PDF files are supported.');
      setFile(null);
      return;
    }
    if (nextFile.size > 5 * 1024 * 1024) {
      setError('The file is larger than the 5 MB limit.');
      setFile(null);
      return;
    }
    setFile(nextFile);
  }

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Resume upload</span>
          <h1>Analyze your resume</h1>
          <p>Upload a PDF or choose a saved resume. Resumes are saved privately to your account so you can revisit the results.</p>
        </div>
      </section>

      {(resumes.data?.length ?? 0) > 0 && (
        <Card>
          <CardContent>
            <label className="field-label">
              Use a saved resume (optional)
              <select
                className="select"
                onChange={(event) => {
                  const next = new URLSearchParams(params);
                  if (event.target.value) next.set('resume', event.target.value);
                  else next.delete('resume');
                  setParams(next, { replace: true });
                }}
                value={saved ? saved.id : ''}
              >
                <option value="">— Upload a new PDF instead —</option>
                {resumes.data?.map((r) => (
                  <option key={r.id} value={r.id}>{r.display_name} (latest: version {r.latest_version.version_number})</option>
                ))}
              </select>
            </label>
          </CardContent>
        </Card>
      )}

      {!saved && (
      <Card>
        <CardContent>
          <div
            className="upload-dropzone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => {
              event.preventDefault();
              selectFile(event.dataTransfer.files[0]);
            }}
          >
            <UploadCloud size={36} />
            <h2>Drop PDF resume here</h2>
            <p>PDF only · up to 5 MB · up to 10 pages. Text-based PDFs give the most accurate results.</p>
            <input
              accept="application/pdf"
              aria-label="Choose a PDF resume"
              hidden
              onChange={(event) => selectFile(event.target.files?.[0])}
              ref={inputRef}
              type="file"
            />
            <Button onClick={() => inputRef.current?.click()} type="button" variant="outline">
              Choose file
            </Button>
          </div>
          {error && <p className="field-error">{error}</p>}
        </CardContent>
      </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Target job (optional)</CardTitle>
          <CardDescription>
            Paste a job description to score the resume against it. Leave empty to compare with the closest job in the
            sample job dataset (static sample data, not live vacancies).
          </CardDescription>
        </CardHeader>
        <CardContent className="form-stack">
          <label className="field-label">
            Job title
            <Input
              onChange={(event) => setJobTitle(event.target.value)}
              placeholder="e.g. Backend Engineer"
              value={jobTitle}
            />
          </label>
          <label className="field-label">
            Job description
            <textarea
              className="textarea"
              onChange={(event) => setJobDescription(event.target.value)}
              placeholder="Paste the job description here"
              rows={8}
              value={jobDescription}
            />
          </label>
        </CardContent>
      </Card>

      {saved && (
        <Card>
          <CardHeader>
            <FileText size={22} />
            <CardTitle>{saved.display_name}</CardTitle>
            <CardDescription>The latest version ({saved.latest_version.version_number}) will be analyzed and saved to your history.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="form-actions">
              <Button disabled={existing.isPending} onClick={() => existing.mutate(saved.id)}>
                {existing.isPending ? 'Analyzing…' : 'Analyze saved resume'}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {!saved && file && (
        <Card>
          <CardHeader>
            <FileText size={22} />
            <CardTitle>{file.name}</CardTitle>
            <CardDescription>{Math.round(file.size / 1024)} KB PDF ready for analysis.</CardDescription>
          </CardHeader>
          <CardContent>
            {mutation.isPending && <Progress label="Upload progress" value={progress} />}
            {mutation.isError && (
              <p className="field-error" role="alert">
                {mutation.error instanceof Error ? mutation.error.message : 'Upload failed'}
              </p>
            )}
            <div className="form-actions">
              <Button disabled={mutation.isPending} onClick={() => mutation.mutate(file)}>
                {mutation.isPending ? 'Processing…' : 'Upload and analyze'}
              </Button>
              <Button
                disabled={mutation.isPending}
                onClick={() => {
                  setFile(null);
                  mutation.reset();
                }}
                variant="ghost"
              >
                Remove file
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

    </div>
  );
}
