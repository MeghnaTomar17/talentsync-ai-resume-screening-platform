import { useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Sparkles } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { Skeleton } from '@/components/ui/Skeleton';
import { SkillEditor } from '@/components/recruiter/SkillEditor';
import { useToast } from '@/hooks/useToast';
import { createJob, getJob, parseJobDescription, updateJob } from '@/services/recruiterService';
import type { Job, JobInput, JobParseResult } from '@/types/api';
import { validateJobForm, type JobFormState as FormState } from '@/lib/jobForm';

function fromJob(job?: Job): FormState {
  return {
    title: job?.title ?? '',
    organization: job?.organization ?? '',
    description: job?.description ?? '',
    required: job?.required_skills ?? [],
    preferred: job?.preferred_skills ?? [],
    responsibilities: job?.responsibilities ?? [],
    minYears: job?.min_experience_years?.toString() ?? '',
    maxYears: job?.max_experience_years?.toString() ?? '',
    level: job?.role_level ?? '',
    location: job?.location ?? '',
    workMode: job?.work_mode ?? '',
  };
}

export function JobFormPage() {
  const { jobId } = useParams();
  const existing = useQuery({ enabled: Boolean(jobId), queryKey: ['job', jobId], queryFn: () => getJob(jobId!) });
  if (jobId && existing.isLoading) return <Skeleton className="skeleton-card tall" />;
  if (jobId && (existing.isError || !existing.data)) {
    return <EmptyState title="Job not found" description="It may have been deleted." />;
  }
  return <JobForm job={existing.data} key={existing.data?.id ?? 'new'} />;
}

function JobForm({ job }: { job?: Job }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [form, setForm] = useState<FormState>(() => fromJob(job));
  const [suggestion, setSuggestion] = useState<JobParseResult | null>(null);
  const [touched, setTouched] = useState(false);
  const errors = validateJobForm(form);
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }));

  const suggest = useMutation({
    mutationFn: () => parseJobDescription(form.description, form.title),
    onSuccess: (result) => {
      setSuggestion(result);
      setForm((f) => ({
        ...f,
        required: result.required_skills,
        preferred: result.preferred_skills,
        responsibilities: result.responsibilities,
        minYears: result.min_experience_years?.toString() ?? f.minYears,
        maxYears: result.max_experience_years?.toString() ?? f.maxYears,
        level: f.level || result.role_level || '',
        location: f.location || result.location || '',
        workMode: f.workMode || result.work_mode || '',
      }));
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Could not read the description', 'error'),
  });

  const save = useMutation({
    mutationFn: (status: 'draft' | 'open') => {
      const payload: JobInput = {
        title: form.title.trim(),
        organization: form.organization.trim(),
        description: form.description,
        required_skills: form.required,
        preferred_skills: form.preferred,
        responsibilities: form.responsibilities,
        min_experience_years: form.minYears === '' ? null : Number(form.minYears),
        max_experience_years: form.maxYears === '' ? null : Number(form.maxYears),
        role_level: form.level.trim(),
        location: form.location.trim(),
        work_mode: form.workMode || null,
      };
      if (job) return updateJob(job.id, payload);
      return createJob({ ...payload, status, extraction: suggestion ? { ...suggestion } : undefined });
    },
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      queryClient.invalidateQueries({ queryKey: ['job', saved.id] });
      showToast(job ? 'Job updated.' : 'Job created.');
      navigate(`/app/jobs/${saved.id}`);
    },
    onError: (e) => showToast(e instanceof Error ? e.message : 'Could not save the job', 'error'),
  });

  function submit(status: 'draft' | 'open') {
    setTouched(true);
    if (Object.keys(errors).length === 0) save.mutate(status);
  }

  const move = (from: 'required' | 'preferred') => (skill: string) => {
    const to = from === 'required' ? 'preferred' : 'required';
    setForm((f) => ({ ...f, [from]: f[from].filter((s) => s !== skill), [to]: [...f[to], skill] }));
  };

  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">{job ? 'Edit job' : 'Create job'}</span>
          <h1>{job ? job.title : 'New job'}</h1>
          <p>
            Paste the description, let TalentSync suggest requirements, then confirm them. Only required skills count
            towards the skill-overlap score; preferred skills are shown separately.
          </p>
        </div>
      </section>

      <form className="page-stack" noValidate onSubmit={(e) => { e.preventDefault(); submit(job ? 'draft' : 'open'); }}>
        <Card>
          <CardHeader><CardTitle>Role</CardTitle></CardHeader>
          <CardContent className="form-grid">
            <label className="field-label">
              Job title
              <Input aria-invalid={touched && Boolean(errors.title)} maxLength={255} onChange={(e) => set('title', e.target.value)} value={form.title} />
              {touched && errors.title && <span className="field-error">{errors.title}</span>}
            </label>
            <label className="field-label">
              Organization / team (optional)
              <Input maxLength={200} onChange={(e) => set('organization', e.target.value)} value={form.organization} />
            </label>
            <label className="field-label">
              Role level (optional)
              <Input maxLength={40} onChange={(e) => set('level', e.target.value)} placeholder="e.g. junior, senior" value={form.level} />
            </label>
            <label className="field-label">
              Location (optional)
              <Input maxLength={200} onChange={(e) => set('location', e.target.value)} value={form.location} />
            </label>
            <label className="field-label">
              Work mode (optional)
              <select className="select" onChange={(e) => set('workMode', e.target.value as FormState['workMode'])} value={form.workMode}>
                <option value="">Not specified</option>
                <option value="onsite">On-site</option>
                <option value="hybrid">Hybrid</option>
                <option value="remote">Remote</option>
              </select>
            </label>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Description</CardTitle>
            <CardDescription>The original text is stored with the job and used for the semantic score.</CardDescription>
          </CardHeader>
          <CardContent className="form-stack">
            <label className="field-label">
              Job description
              <textarea
                aria-invalid={touched && Boolean(errors.description)}
                className="textarea"
                maxLength={20000}
                onChange={(e) => set('description', e.target.value)}
                rows={10}
                value={form.description}
              />
              {touched && errors.description && <span className="field-error">{errors.description}</span>}
            </label>
            <div className="form-actions wrap">
              <Button
                disabled={!form.description.trim() || suggest.isPending}
                onClick={() => suggest.mutate()}
                type="button"
                variant="outline"
              >
                <Sparkles size={16} /> {suggest.isPending ? 'Reading…' : 'Suggest requirements from the description'}
              </Button>
            </div>
            {suggestion && (
              <div className="notice" role="status">
                <strong>Suggestions applied — review them below.</strong> Rules-based extraction ({suggestion.parser_version}); nothing is
                final until you save.
                {suggestion.notes.length > 0 && <ul className="notice-list">{suggestion.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
                {suggestion.experience_evidence && <p className="muted-note">Experience found in: “{suggestion.experience_evidence}”</p>}
                {suggestion.education.length > 0 && (
                  <p className="muted-note">Education mentioned (not used for scoring): {suggestion.education.join(' · ')}</p>
                )}
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Requirements</CardTitle>
            <CardDescription>Required and preferred skills are separate. Use the arrows to move a skill between them.</CardDescription>
          </CardHeader>
          <CardContent className="form-stack">
            <SkillEditor
              hint="Used for the skill-overlap score. If empty, skills detected in the description are used."
              label="Required skills"
              moveLabel="Move to preferred"
              onChange={(skills) => set('required', skills)}
              onMove={move('required')}
              skills={form.required}
            />
            <SkillEditor
              hint="Shown for each candidate; never changes the score."
              label="Preferred skills"
              moveLabel="Move to required"
              onChange={(skills) => set('preferred', skills)}
              onMove={move('preferred')}
              skills={form.preferred}
            />
            <div className="form-grid">
              <label className="field-label">
                Minimum experience (years, optional)
                <Input inputMode="numeric" min={0} onChange={(e) => set('minYears', e.target.value)} type="number" value={form.minYears} />
              </label>
              <label className="field-label">
                Maximum experience (years, optional)
                <Input inputMode="numeric" min={0} onChange={(e) => set('maxYears', e.target.value)} type="number" value={form.maxYears} />
              </label>
            </div>
            {errors.experience && <p className="field-error" role="alert">{errors.experience}</p>}
            <p className="muted-cell">Experience is shown to you for context. It is not used in the score.</p>
            {form.responsibilities.length > 0 && (
              <details>
                <summary className="details-summary">Responsibilities ({form.responsibilities.length})</summary>
                <ul className="notice-list">{form.responsibilities.map((r) => <li key={r}>{r}</li>)}</ul>
              </details>
            )}
          </CardContent>
        </Card>

        {job && job.parsed_count > 0 && (
          <p className="muted-note">
            Changing the title, description or skills marks existing scores as out of date until you re-score the job.
          </p>
        )}
        <div className="form-actions wrap">
          {job ? (
            <Button disabled={save.isPending} type="submit">{save.isPending ? 'Saving…' : 'Save changes'}</Button>
          ) : (
            <>
              <Button disabled={save.isPending} type="submit">{save.isPending ? 'Saving…' : 'Save and open'}</Button>
              <Button disabled={save.isPending} onClick={() => submit('draft')} type="button" variant="outline">Save as draft</Button>
            </>
          )}
          <Button onClick={() => navigate(job ? `/app/jobs/${job.id}` : '/app/jobs')} type="button" variant="ghost">Cancel</Button>
        </div>
      </form>
    </div>
  );
}
