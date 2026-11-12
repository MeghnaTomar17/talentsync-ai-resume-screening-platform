import { useRef, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { FileText, UploadCloud } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { Progress } from '@/components/ui/Progress';
import { useToast } from '@/hooks/useToast';
import { analyzeResume, uploadResume } from '@/services/resumeService';
import { saveAnalysis, saveUpload } from '@/store/resumeStore';

export function ResumeUploadPage() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');
  const [jobTitle, setJobTitle] = useState('');
  const [jobDescription, setJobDescription] = useState('');
  const { showToast } = useToast();

  const mutation = useMutation({
    mutationFn: async (selectedFile: File) => {
      setProgress(25);
      const uploaded = await uploadResume(selectedFile);
      saveUpload(uploaded);
      setProgress(70);
      // Send the original text: skill extraction needs symbols such as C++, C# and .NET.
      // The backend cleans the text itself for job retrieval.
      const analysis = await analyzeResume(uploaded.resume_text || uploaded.cleaned_text || '', {
        description: jobDescription,
        title: jobTitle,
      });
      saveAnalysis(analysis);
      setProgress(100);
      return { uploaded, analysis };
    },
    onSuccess: () => showToast('Resume uploaded and analyzed.'),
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
          <h1>Upload a candidate resume</h1>
          <p>Drag in a PDF or use the file picker to run parsing and analysis.</p>
        </div>
      </section>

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

      <Card>
        <CardHeader>
          <CardTitle>Target job (optional)</CardTitle>
          <CardDescription>
            Paste a job description to score the resume against it. Leave empty to use the best match from the job dataset.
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

      {file && (
        <Card>
          <CardHeader>
            <FileText size={22} />
            <CardTitle>{file.name}</CardTitle>
            <CardDescription>{Math.round(file.size / 1024)} KB PDF ready for analysis.</CardDescription>
          </CardHeader>
          <CardContent>
            <Progress value={progress} />
            <div className="form-actions">
              <Button disabled={mutation.isPending} onClick={() => mutation.mutate(file)}>
                {mutation.isPending ? 'Processing...' : 'Upload and analyze'}
              </Button>
            </div>
          </CardContent>
        </Card>
      )}

      {mutation.isSuccess && (
        <Card>
          <CardHeader>
            <CardTitle>Upload complete</CardTitle>
            <CardDescription>
              Parser: {mutation.data.uploaded.extraction_metadata?.parser_used || 'Unknown'} ·{' '}
              {mutation.data.uploaded.extraction_metadata?.page_count ?? '?'} page(s) ·{' '}
              {mutation.data.uploaded.extraction_metadata?.word_count ?? '?'} words · Extraction quality indicator:{' '}
              {mutation.data.uploaded.extraction_metadata?.quality_indicator ?? 0}/100
            </CardDescription>
          </CardHeader>
          {(mutation.data.uploaded.extraction_metadata?.warnings?.length ?? 0) > 0 && (
            <CardContent>
              <ul className="notice-list" aria-label="Extraction warnings">
                {mutation.data.uploaded.extraction_metadata?.warnings?.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
                {mutation.data.uploaded.extraction_metadata?.recommendations?.map((tip) => (
                  <li key={tip}>{tip}</li>
                ))}
              </ul>
            </CardContent>
          )}
        </Card>
      )}
    </div>
  );
}
