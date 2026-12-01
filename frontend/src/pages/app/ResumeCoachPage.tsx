import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Copy } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { AnalysisPicker } from '@/components/privacy/AnalysisPicker';
import { ConsentPanel } from '@/components/privacy/ConsentPanel';
import { AiError } from '@/components/privacy/AiError';
import { useSelectedAnalysis } from '@/hooks/useSelectedAnalysis';
import { useConsent } from '@/hooks/useConsent';
import { useToast } from '@/hooks/useToast';
import { listSavedFeedback, requestResumeFeedback, updateFeedbackRecommendation } from '@/services/resumeService';
import type { ResumeFeedbackData } from '@/types/api';
import './ResumeCoachPage.css';
import type { CoachSection } from '@/types/api';

/** A suggestion the user can edit, keep or dismiss before copying it. */
function EditableSuggestion({ initial }: { initial: string }) {
  const [text, setText] = useState(initial);
  const [dismissed, setDismissed] = useState(false);
  const { showToast } = useToast();
  if (dismissed) {
    return (
      <li className="suggestion dismissed">
        <span>Dismissed.</span>
        <Button onClick={() => setDismissed(false)} size="sm" variant="ghost">Undo</Button>
      </li>
    );
  }
  return (
    <li className="suggestion">
      <label className="sr-only" htmlFor={`s-${initial.slice(0, 24)}`}>Edit suggestion</label>
      <textarea className="textarea compact" id={`s-${initial.slice(0, 24)}`} onChange={(e) => setText(e.target.value)} rows={2} value={text} />
      <div className="actions-cell">
        <Button
          aria-label="Copy suggestion"
          onClick={() => navigator.clipboard?.writeText(text).then(() => showToast('Copied.'), () => showToast('Copy failed', 'error'))}
          size="sm"
          variant="ghost"
        >
          <Copy size={14} /> Copy
        </Button>
        <Button onClick={() => setDismissed(true)} size="sm" variant="ghost">Dismiss</Button>
      </div>
    </li>
  );
}

function SectionCard({ section }: { section: CoachSection }) {
  return (
    <Card>
      <CardHeader>
        <div className="card-title-row">
          <CardTitle>{section.title}</CardTitle>
          <Badge className={section.confidence === 'low' ? 'badge-warning' : ''}>Confidence: {section.confidence}</Badge>
        </div>
        <CardDescription>{section.assessment}</CardDescription>
      </CardHeader>
      <CardContent className="form-stack">
        {section.evidence.length > 0 && (
          <div>
            <strong className="label-small">From your resume</strong>
            <ul className="evidence-list">
              {section.evidence.map((e) => (
                <li key={e.quote}>
                  {e.verified ? (
                    <CheckCircle2 aria-label="Found in your resume" className="ok-icon" size={15} />
                  ) : (
                    <AlertTriangle aria-label="Not found in your resume" className="warn-icon" size={15} />
                  )}
                  <q>{e.quote}</q>
                  {!e.verified && <span className="muted-cell"> — not found in your resume text; treat with caution</span>}
                </li>
              ))}
            </ul>
          </div>
        )}
        {section.suggestions.length > 0 && (
          <div>
            <strong className="label-small">Suggestions (optional — edit or dismiss)</strong>
            <ul className="suggestion-list">
              {section.suggestions.map((s) => <EditableSuggestion initial={s} key={s} />)}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

export function ResumeCoachPage() {
  const { list, selected, select } = useSelectedAnalysis();
  const consent = useConsent('gemini_resume_feedback');
  const queryClient = useQueryClient();
  const [feedbackId, setFeedbackId] = useState<string>();
  const saved = useQuery({
    queryKey: ['saved-feedback', selected?.id],
    queryFn: () => listSavedFeedback(selected!.id),
    enabled: Boolean(selected?.id),
  });
  const feedback = useMutation({
    mutationFn: (analysisId: string) => requestResumeFeedback(analysisId),
    onSuccess: (created) => {
      setFeedbackId(created.id ?? undefined);
      queryClient.setQueryData<ResumeFeedbackData[]>(['saved-feedback', created.analysis_id], (items = []) => [created, ...items]);
    },
  });
  const data = feedback.data ?? saved.data?.find((item) => item.id === feedbackId) ?? saved.data?.[0];
  const structured = data?.structured;
  const recommendationProgress = useMutation({
    mutationFn: ({ artifactId, itemId, completed }: { artifactId: string; itemId: string; completed: boolean }) =>
      updateFeedbackRecommendation(artifactId, itemId, completed),
    onMutate: async ({ artifactId, itemId, completed }) => {
      await queryClient.cancelQueries({ queryKey: ['saved-feedback', selected?.id] });
      const previous = queryClient.getQueryData<ResumeFeedbackData[]>(['saved-feedback', selected?.id]);
      queryClient.setQueryData<ResumeFeedbackData[]>(['saved-feedback', selected?.id], (items = []) => items.map((item) => {
        if (item.id !== artifactId) return item;
        const recommendations = (item.recommendation_items ?? []).map((entry) => entry.id === itemId ? { ...entry, completed } : entry);
        const completedCount = recommendations.filter((entry) => entry.completed).length;
        return { ...item, recommendation_items: recommendations, progress: {
          percent: recommendations.length ? Math.round(completedCount * 100 / recommendations.length) : 0,
          completed_items: completedCount, total_items: recommendations.length, revision: item.progress?.revision ?? 0,
        } };
      }));
      return { previous };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(['saved-feedback', selected?.id], context.previous);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['saved-feedback', selected?.id] }),
  });

  return (
    <div className="page-stack resume-coach-page">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Career Coach (optional AI)</span>
          <h1>Resume feedback</h1>
          <p>
            Suggestions generated by Google Gemini, only after you agree and press Generate. They are suggestions, not facts:
            never add anything to your resume that you have not done. They never change your score.
          </p>
        </div>
      </section>

      <AnalysisPicker list={list} select={(id) => { feedback.reset(); select(id); }} selected={selected} />

      {selected && consent.isLoading && <Skeleton className="skeleton-card" />}
      {selected && consent.isError && <EmptyState title="Could not load consent settings" description="Reload the page to try again." />}
      {selected && consent.state && <ConsentPanel state={consent.state} />}

      {selected && saved.isLoading && <Skeleton className="skeleton-card" />}
      {selected && saved.isError && <EmptyState title="Saved feedback could not be loaded" description="Your resume analysis remains safe. Reload to try again." />}
      {selected && (consent.state?.granted || (saved.data?.length ?? 0) > 0) && (
        <>
          {saved.data && saved.data.length > 0 && <section className="coach-history" aria-label="Saved feedback history">
            <div className="card-title-row"><strong>Saved feedback</strong><span className="muted-cell">{saved.data.length} generations</span></div>
            <div className="coach-history-list">{saved.data.map((item) => <button className={`coach-history-item${data?.id === item.id ? ' is-active' : ''}`} key={item.id ?? item.created_at ?? item.target} onClick={() => { feedback.reset(); setFeedbackId(item.id ?? undefined); }} type="button"><strong>{item.target || 'Resume feedback'}</strong><small>{item.created_at ? new Date(item.created_at).toLocaleString() : 'Saved'}</small></button>)}</div>
          </section>}
          {consent.state?.granted && <div className="form-actions wrap">
            <Button disabled={feedback.isPending} onClick={() => feedback.mutate(selected.id)}>
              {feedback.isPending ? 'Generating…' : data ? 'Generate again' : 'Generate feedback'}
            </Button>
            <span className="muted-cell">Sends the resume version used by this analysis ({selected.resume_name} v{selected.version_number}).</span>
          </div>}
          {feedback.isPending && <Skeleton className="skeleton-card tall" />}
          {consent.state?.granted && feedback.isError && !data && <AiError error={feedback.error} />}
          {consent.state?.granted && feedback.isError && data && <div className="coach-preserved-error" role="alert"><AlertTriangle size={17} /><span>We could not generate an updated response. Your previously saved feedback and progress are still available.</span></div>}
          {data && structured && (
            <>
              {recommendationProgress.isError && <div className="coach-preserved-error" role="alert"><AlertTriangle size={17} /><span>We couldn't save that checklist change. Your previous state was restored; try the item again.</span></div>}
              <div className="coach-overview"><span className="section-kicker">Saved AI review</span><h2>{data.target || selected?.job_title || 'Resume feedback'}</h2><p>{structured.overall_summary}</p><div className="coach-overview-meta">{selected?.resume_name} · Analysis score remains unchanged · {data.generated_at ? new Date(data.generated_at).toLocaleString() : 'Saved'}</div></div>
              <Card>
                <CardHeader>
                  <CardTitle>Overall</CardTitle>
                  <CardDescription>
                    AI-generated for {data.target || 'your target role'} · {data.model} · {data.generated_at ? new Date(data.generated_at).toLocaleString() : ''}
                  </CardDescription>
                </CardHeader>
                <CardContent className="form-stack">
                  {structured.unverified_evidence_count > 0 && (
                    <p className="notice" role="note">
                      {structured.unverified_evidence_count} quoted passage(s) could not be found in your resume text and are marked below.
                    </p>
                  )}
                  {structured.top_suggestions.length > 0 && (
                    <div>
                      <strong className="label-small">Most useful suggestions</strong>
                      <ul className="suggestion-list">{structured.top_suggestions.map((s) => <EditableSuggestion initial={s} key={s} />)}</ul>
                    </div>
                  )}
                </CardContent>
              </Card>
              <div className="analysis-grid">
                {structured.sections.map((section) => <SectionCard key={section.area} section={section} />)}
              </div>
              {(structured.missing_evidence.length > 0 || structured.uncertainties.length > 0) && (
                <div className="analysis-grid">
                  {structured.missing_evidence.length > 0 && (
                    <Card>
                      <CardHeader>
                        <CardTitle>Missing evidence</CardTitle>
                        <CardDescription>What the role needs that the resume does not show. Add it only if it is true.</CardDescription>
                      </CardHeader>
                      <CardContent><ul className="notice-list">{structured.missing_evidence.map((m) => <li key={m}>{m}</li>)}</ul></CardContent>
                    </Card>
                  )}
                  {structured.uncertainties.length > 0 && (
                    <Card>
                      <CardHeader><CardTitle>Where the AI was unsure</CardTitle></CardHeader>
                      <CardContent><ul className="notice-list">{structured.uncertainties.map((u) => <li key={u}>{u}</li>)}</ul></CardContent>
                    </Card>
                  )}
                </div>
              )}
              {(data.recommendation_items?.length ?? 0) > 0 && <Card className="coach-checklist-card"><CardHeader><CardTitle>Improvement checklist</CardTitle><CardDescription>Track actions you have completed. Progress is saved to your account and does not change your scores.</CardDescription><div className="coach-check-progress"><span style={{ width: `${data.progress?.percent ?? 0}%` }} /></div><small>{data.progress?.completed_items ?? 0} of {data.progress?.total_items ?? data.recommendation_items?.length ?? 0} recommendations complete</small></CardHeader><CardContent className="coach-checklist">{data.recommendation_items?.map((item) => <label className={`coach-check-item${item.completed ? ' is-complete' : ''}`} key={item.id}><input checked={Boolean(item.completed)} disabled={recommendationProgress.isPending || !data.id} onChange={(event) => data.id && recommendationProgress.mutate({ artifactId: data.id, itemId: item.id, completed: event.target.checked })} type="checkbox" /><span>{item.text}</span></label>)}</CardContent></Card>}
            </>
          )}
        </>
      )}
    </div>
  );
}
