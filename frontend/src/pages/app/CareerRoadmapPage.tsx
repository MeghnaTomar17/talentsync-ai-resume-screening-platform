import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, Clock3, Map, Plus, Trash2 } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import Button from '@/components/ui/Button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle, EmptyState } from '@/components/ui/Card';
import { Input } from '@/components/ui/Input';
import { Skeleton } from '@/components/ui/Skeleton';
import { AnalysisPicker } from '@/components/privacy/AnalysisPicker';
import { ConsentPanel } from '@/components/privacy/ConsentPanel';
import { AiError } from '@/components/privacy/AiError';
import { useAuth } from '@/hooks/useAuth';
import { useSelectedAnalysis } from '@/hooks/useSelectedAnalysis';
import { useConsent } from '@/hooks/useConsent';
import {
  deleteSavedRoadmap, listSavedRoadmaps, requestCareerRoadmap,
  updateRoadmapChecklist, updateRoadmapMilestone,
} from '@/services/resumeService';
import type { CareerRoadmapData, ExperienceLevel } from '@/types/api';
import './CareerRoadmapPage.css';

export function CareerRoadmapPage() {
  const { user } = useAuth();
  const { list, selected, select } = useSelectedAnalysis();
  const consent = useConsent('gemini_career_roadmap');
  const queryClient = useQueryClient();
  const [targetRole, setTargetRole] = useState('');
  const [level, setLevel] = useState<ExperienceLevel | ''>('');
  const [goals, setGoals] = useState('');
  const [activeId, setActiveId] = useState<string>();
  const roadmaps = useQuery({ queryKey: ['saved-roadmaps'], queryFn: listSavedRoadmaps });
  const forAnalysis = useMemo(
    () => (roadmaps.data ?? []).filter((item) => item.analysis_id === selected?.id),
    [roadmaps.data, selected?.id],
  );
  const active = forAnalysis.find((item) => item.id === activeId) ?? forAnalysis[0];

  const generate = useMutation({
    mutationFn: () => requestCareerRoadmap(selected!.id, {
      targetRole: targetRole || user?.target_role || selected?.job_title || undefined,
      experienceLevel: level, learningGoals: goals,
    }),
    onSuccess: (created) => {
      setActiveId(created.id ?? undefined);
      queryClient.setQueryData<CareerRoadmapData[]>(['saved-roadmaps'], (items = []) => [created, ...items]);
    },
  });

  const progress = useMutation({
    mutationFn: ({ roadmapId, itemId, completed }: { roadmapId: string; itemId: string; completed: boolean }) =>
      updateRoadmapChecklist(roadmapId, itemId, completed),
    onMutate: async ({ roadmapId, itemId, completed }) => {
      await queryClient.cancelQueries({ queryKey: ['saved-roadmaps'] });
      const previous = queryClient.getQueryData<CareerRoadmapData[]>(['saved-roadmaps']);
      queryClient.setQueryData<CareerRoadmapData[]>(['saved-roadmaps'], (items = []) => items.map((roadmap) => {
        if (roadmap.id !== roadmapId) return roadmap;
        const steps = roadmap.structured?.steps ?? [];
        const updatedSteps = steps.map((step) => {
          const checklistItems = step.checklist_items?.map((item) => item.id === itemId ? { ...item, completed } : item);
          return { ...step, checklist_items: checklistItems,
            completed: checklistItems?.length ? checklistItems.every((item) => item.completed) : step.completed };
        });
        const allItems = updatedSteps.flatMap((step) => step.checklist_items ?? []);
        const completedItems = allItems.filter((item) => item.completed).length;
        const completedMilestones = updatedSteps.filter((step) => step.checklist_items?.length
          ? step.checklist_items.every((item) => item.completed) : step.completed).length;
        return {
          ...roadmap,
          structured: roadmap.structured ? { ...roadmap.structured, steps: updatedSteps } : roadmap.structured,
          progress: {
            percent: updatedSteps.length ? Math.round(completedMilestones * 100 / updatedSteps.length) : 0,
            completed_items: completedItems, total_items: allItems.length,
            completed_milestones: completedMilestones, total_milestones: updatedSteps.length,
            revision: roadmap.progress?.revision ?? 0,
          },
        };
      }));
      return { previous };
    },
    onError: (_error, _variables, context) => {
      if (context?.previous) queryClient.setQueryData(['saved-roadmaps'], context.previous);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['saved-roadmaps'] }),
  });

  const milestone = useMutation({
    mutationFn: ({ roadmapId, milestoneId, completed }: { roadmapId: string; milestoneId: string; completed: boolean }) =>
      updateRoadmapMilestone(roadmapId, milestoneId, completed),
    onSuccess: (updated) => queryClient.setQueryData<CareerRoadmapData[]>(['saved-roadmaps'], (items = []) =>
      items.map((item) => item.id === updated.id ? updated : item)),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ['saved-roadmaps'] }),
  });

  const remove = useMutation({
    mutationFn: deleteSavedRoadmap,
    onSuccess: (_result, id) => {
      queryClient.setQueryData<CareerRoadmapData[]>(['saved-roadmaps'], (items = []) => items.filter((item) => item.id !== id));
      setActiveId(undefined);
    },
  });

  const defaultRole = user?.target_role || selected?.job_title || '';
  const plan = active?.structured;

  return (
    <main className="page-stack roadmap-page">
      <section className="page-heading roadmap-heading">
        <div>
          <span className="section-kicker">Career intelligence · optional AI</span>
          <h1>{active?.target_role || 'Your learning roadmap'}</h1>
          <p>A practical sequence built from your skills and gaps. Your resume text is not sent for roadmap generation.</p>
        </div>
        <div className="roadmap-heading-icon" aria-hidden="true"><Map /></div>
      </section>

      <AnalysisPicker list={list} select={(id) => { select(id); setActiveId(undefined); generate.reset(); }} selected={selected} />

      {selected && consent.isLoading && <Skeleton className="skeleton-card" />}
      {selected && consent.isError && <EmptyState title="Could not load consent settings" description="Reload the page to try again." />}
      {selected && consent.state && <ConsentPanel state={consent.state} />}

      {selected && (consent.state?.granted || forAnalysis.length > 0) && (
        <>
          {consent.state?.granted && <Card className="roadmap-input-card">
            <CardHeader>
              <CardTitle>Create a roadmap</CardTitle>
              <CardDescription>Each generation is saved separately, so your existing roadmaps and progress stay available.</CardDescription>
            </CardHeader>
            <CardContent>
              <form className="form-grid" onSubmit={(event) => { event.preventDefault(); generate.mutate(); }}>
                <label className="field-label">Target role
                  <Input maxLength={255} onChange={(e) => setTargetRole(e.target.value)} placeholder={defaultRole || 'e.g. Backend Engineer'} value={targetRole} />
                </label>
                <label className="field-label">Your experience level
                  <select className="select" onChange={(e) => setLevel(e.target.value as ExperienceLevel | '')} value={level}>
                    <option value="">Prefer not to say</option><option value="beginner">Beginner</option>
                    <option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
                  </select>
                </label>
                <label className="field-label span-2">Learning goals
                  <textarea className="textarea compact" maxLength={500} onChange={(e) => setGoals(e.target.value)} placeholder="What would you like to build or achieve?" rows={2} value={goals} />
                </label>
                <div className="form-actions span-2">
                  <Button disabled={generate.isPending} type="submit"><Plus size={16} />{generate.isPending ? 'Generating…' : 'Generate roadmap'}</Button>
                  {generate.isPending && <span className="muted-cell" role="status">Building and saving your milestones…</span>}
                </div>
              </form>
            </CardContent>
          </Card>}
          {consent.state?.granted && generate.isError && <AiError error={generate.error} />}

          {roadmaps.isLoading && <Skeleton className="skeleton-card" />}
          {roadmaps.isError && <EmptyState title="Saved roadmaps could not be loaded" description="Your saved roadmap data is still on your account. Try reloading." />}
          {forAnalysis.length > 0 && (
            <section className="roadmap-history" aria-label="Saved roadmaps">
              <div className="roadmap-section-heading"><div><span className="section-kicker">Your library</span><h2>Saved roadmaps</h2></div><Badge>{forAnalysis.length} saved</Badge></div>
              <div className="roadmap-history-list">
                {forAnalysis.map((item) => (
                  <button className={`roadmap-history-item${active?.id === item.id ? ' is-active' : ''}`} key={item.id ?? item.created_at ?? item.target_role} onClick={() => setActiveId(item.id ?? undefined)} type="button">
                    <span><strong>{item.target_role}</strong><small>{item.created_at ? new Date(item.created_at).toLocaleDateString() : 'Saved'} · {item.progress?.percent ?? 0}% complete</small></span>
                    {active?.id === item.id && <Check size={16} aria-label="Selected" />}
                  </button>
                ))}
              </div>
            </section>
          )}

          {plan && active && (
            <section className="roadmap-results" aria-labelledby="roadmap-title">
              <div className="roadmap-overview">
                <div className="roadmap-overview-top"><div><span className="section-kicker">Personal roadmap</span><h2 id="roadmap-title">{plan.goal}</h2></div><Badge>{active.progress?.percent ?? 0}% complete</Badge></div>
                <p className="roadmap-summary">{plan.summary}</p>
                <div className="roadmap-progress-track" role="progressbar" aria-label="Roadmap completion" aria-valuemin={0} aria-valuemax={100} aria-valuenow={active.progress?.percent ?? 0}><span style={{ width: `${active.progress?.percent ?? 0}%` }} /></div>
                <div className="roadmap-stats">
                  <span><strong>{active.progress?.completed_milestones ?? 0}/{plan.steps.length}</strong> milestones complete</span>
                  <span><strong>{active.progress?.completed_items ?? 0}/{active.progress?.total_items ?? 0}</strong> learning checks</span>
                  <span><Clock3 size={15} />{plan.steps.filter((step) => step.estimated_effort).length} effort estimates</span>
                </div>
                <div className="roadmap-save-state" role="status">{progress.isPending || milestone.isPending ? 'Saving progress…' : 'All changes saved'} · Updated {active.updated_at ? new Date(active.updated_at).toLocaleString() : 'just now'}</div>
                {progress.isError && <p className="coach-preserved-error" role="alert">Progress was not saved. Your previous state was restored; you can try the checklist item again.</p>}
              </div>

              <div className="roadmap-section-heading"><div><span className="section-kicker">Your next steps</span><h2>Milestones</h2></div><span className="muted-cell">{plan.steps.length} steps</span></div>
              <div className="roadmap-milestones">
                {plan.steps.map((step) => (
                  <article className="roadmap-milestone" key={step.milestone_id ?? step.order}>
                    <div className="roadmap-milestone-top"><span className="roadmap-number">{step.order}</span><div className="roadmap-milestone-title"><h3>{step.skill}</h3><div className="roadmap-meta">{step.estimated_effort && <span className="roadmap-duration">Estimate: {step.estimated_effort}</span>}<Badge>{step.completed ? 'Complete' : 'In progress'}</Badge></div></div></div>
                    <p className="roadmap-why">{step.why_it_matters}</p>
                    {step.already_in_resume && <p className="roadmap-existing">You already show this skill; this milestone focuses on deeper practice.</p>}
                    {!!step.learning_sequence?.length && <div className="roadmap-objectives"><h4>Learning objectives</h4><ol>{step.learning_sequence.map((item, index) => <li key={`${index}-${item}`}>{item}</li>)}</ol></div>}
                    <div className="roadmap-practice"><strong>Practical assignment</strong><p>{step.practice_activity}</p></div>
                    {!!step.checklist_items?.length && <fieldset className="roadmap-checklist"><legend>Completion checklist</legend>{step.checklist_items.map((item) => <label className={`roadmap-check-item${item.completed ? ' is-complete' : ''}`} key={item.id}><input checked={Boolean(item.completed)} disabled={progress.isPending} onChange={(event) => active.id && progress.mutate({ roadmapId: active.id, itemId: item.id, completed: event.target.checked })} type="checkbox" /><span>{item.label}</span></label>)}</fieldset>}
                    <div className="roadmap-card-actions"><Button disabled={milestone.isPending} onClick={() => active.id && step.milestone_id && milestone.mutate({ roadmapId: active.id, milestoneId: step.milestone_id, completed: !step.completed })} size="sm" variant="secondary">{step.completed ? 'Mark in progress' : 'Mark complete'}</Button></div>
                  </article>
                ))}
              </div>
              {!!plan.notes.length && <Card><CardHeader><CardTitle>Notes for your plan</CardTitle></CardHeader><CardContent><ul className="notice-list">{plan.notes.map((note, index) => <li key={`${index}-${note}`}>{note}</li>)}</ul></CardContent></Card>}
              <div className="roadmap-footer"><span>Generated with {active.model}. Learning effort is approximate; independently review resources.</span><Button disabled={remove.isPending} onClick={() => { if (active.id && window.confirm('Delete this saved roadmap and its progress?')) remove.mutate(active.id); }} size="sm" variant="ghost"><Trash2 size={15} />Delete roadmap</Button></div>
            </section>
          )}
          {!roadmaps.isLoading && forAnalysis.length === 0 && !generate.isPending && <EmptyState title="No saved roadmap yet" description="Create a roadmap when you are ready. It will remain available with your account." />}
        </>
      )}
    </main>
  );
}
