import { describe, expect, it, vi, beforeEach } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ConsentPanel } from '@/components/privacy/ConsentPanel';
import { ResumeCoachPage } from '@/pages/app/ResumeCoachPage';
import { CareerRoadmapPage } from '@/pages/app/CareerRoadmapPage';
import { ApiError } from '@/api/client';
import { candidateUser, renderWithProviders } from '@/test/render';
import * as resumeService from '@/services/resumeService';
import type { ConsentState, ResumeFeedbackData } from '@/types/api';

const consent = (purpose: ConsentState['purpose'], granted: boolean, extra: Partial<ConsentState> = {}): ConsentState => ({
  purpose, provider: 'google_gemini', granted, current_policy_version: '2026-11-13', policy_version: granted ? '2026-11-13' : null,
  description: 'Resume Coach: TalentSync sends the text of the selected resume version to Google Gemini.',
  data_sent: ['Resume text of the selected version'], data_not_sent: ['Your scores'], ...extra,
});
let consents: ConsentState[] = [];
const feedback: ResumeFeedbackData = {
  feedback: '', suggestions: ['Quantify results'], model: 'gemini-2.5-flash', target: 'Backend Engineer',
  structured: {
    overall_summary: 'A clear backend profile.',
    sections: [{ area: 'measurable_impact', title: 'Measurable impact', assessment: 'Few figures.', confidence: 'medium',
      evidence: [{ quote: 'Built REST APIs', verified: true }, { quote: 'Increased revenue by 300%', verified: false }],
      suggestions: ['Consider adding your real figures.'] }],
    missing_evidence: ['Kubernetes'], top_suggestions: ['Quantify results'], uncertainties: [], unverified_evidence_count: 1,
  },
};

vi.mock('@/services/resumeService', () => ({
  listAnalyses: vi.fn(async () => [{ id: 'a1', created_at: '2026-11-13T10:00:00Z', resume_id: 'r1', resume_name: 'CV.pdf',
    version_number: 1, job_title: 'Backend Engineer', job_source: 'provided', ats_score: 70, scoring_version: 'ats-1.0',
    extractor_version: 'e', vocabulary_version: 'v' }]),
  listConsents: vi.fn(async () => consents),
  updateConsent: vi.fn(async () => consents[0]),
  requestResumeFeedback: vi.fn(async () => feedback),
  listSavedFeedback: vi.fn(async () => []),
  updateFeedbackRecommendation: vi.fn(async () => feedback),
  requestCareerRoadmap: vi.fn(async () => ({ id: 'roadmap-1', analysis_id: 'a1', target_role: 'Backend Engineer', roadmap: '', recommendations: [],
    structured: { goal: 'Backend role', summary: 'Plan', notes: [], steps: [{ order: 1, skill: 'Kubernetes', why_it_matters: 'Deploys',
      learning_sequence: ['Pods'], practice_activity: 'Deploy an API', estimated_effort: 'about 2 weeks', completion_criteria: ['App runs'],
      milestone_id: 'step-1', checklist_items: [{ id: 'check-1', label: 'App runs' }], already_in_resume: false }] },
    progress: { percent: 0, completed_items: 0, total_items: 1, completed_milestones: 0, total_milestones: 1, revision: 0 } })),
  listSavedRoadmaps: vi.fn(async () => []),
  updateRoadmapChecklist: vi.fn(),
  updateRoadmapMilestone: vi.fn(),
  deleteSavedRoadmap: vi.fn(),
}));

beforeEach(() => vi.clearAllMocks());

describe('consent panel', () => {
  it('starts unchecked, lists what is sent and saves only after ticking', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ConsentPanel state={consent('gemini_resume_feedback', false)} />);
    expect(screen.getByText('Resume text of the selected version')).toBeInTheDocument();
    expect(screen.getByText('Your scores')).toBeInTheDocument();
    const box = screen.getByRole('checkbox');
    expect(box).not.toBeChecked();
    expect(screen.getByRole('button', { name: 'Save consent' })).toBeDisabled();
    await user.click(box);
    await user.click(screen.getByRole('button', { name: 'Save consent' }));
    expect(resumeService.updateConsent).toHaveBeenCalledWith('gemini_resume_feedback', true, '2026-11-13');
  });

  it('asks again when the notice changed', () => {
    renderWithProviders(<ConsentPanel state={consent('gemini_resume_feedback', false, { needs_review: true, policy_version: '2026-11-12' })} />);
    expect(screen.getByText(/This notice changed since you last agreed/)).toBeInTheDocument();
  });

  it('lets the user withdraw', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ConsentPanel state={consent('gemini_career_roadmap', true)} />);
    await user.click(screen.getByRole('button', { name: 'Withdraw consent' }));
    expect(resumeService.updateConsent).toHaveBeenCalledWith('gemini_career_roadmap', false, '2026-11-13');
  });
});

describe('resume coach', () => {
  it('reopens saved feedback without requesting Gemini again', async () => {
    consents = [consent('gemini_resume_feedback', true)];
    vi.mocked(resumeService.listSavedFeedback).mockResolvedValueOnce([{ ...feedback, id: 'saved-feedback', analysis_id: 'a1' }]);
    renderWithProviders(<ResumeCoachPage />, { user: candidateUser });
    expect(await screen.findByText('A clear backend profile.')).toBeInTheDocument();
    expect(resumeService.requestResumeFeedback).not.toHaveBeenCalled();
  });

  it('opening the page without consent sends nothing', async () => {
    consents = [consent('gemini_resume_feedback', false)];
    renderWithProviders(<ResumeCoachPage />, { user: candidateUser });
    expect(await screen.findByText(/your consent is needed/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Generate feedback' })).not.toBeInTheDocument();
    expect(resumeService.requestResumeFeedback).not.toHaveBeenCalled();
  });

  it('with consent, generates on request and flags unverified evidence', async () => {
    consents = [consent('gemini_resume_feedback', true)];
    const user = userEvent.setup();
    renderWithProviders(<ResumeCoachPage />, { user: candidateUser });
    const button = await screen.findByRole('button', { name: 'Generate feedback' });
    expect(resumeService.requestResumeFeedback).not.toHaveBeenCalled();
    await user.click(button);
    expect(resumeService.requestResumeFeedback).toHaveBeenCalledWith('a1');
    expect(await screen.findByText('Measurable impact')).toBeInTheDocument();
    expect(screen.getByLabelText('Not found in your resume')).toBeInTheDocument();
    expect(screen.getByText(/could not be found in your resume text/)).toBeInTheDocument();
    expect(screen.getByDisplayValue('Consider adding your real figures.')).toBeInTheDocument(); // editable
  });

  it('explains a provider failure without hiding the analysis', async () => {
    consents = [consent('gemini_resume_feedback', true)];
    vi.mocked(resumeService.requestResumeFeedback).mockRejectedValueOnce(new ApiError('no key', 'ai_not_configured', 503));
    const user = userEvent.setup();
    renderWithProviders(<ResumeCoachPage />, { user: candidateUser });
    await user.click(await screen.findByRole('button', { name: 'Generate feedback' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('no Gemini API key');
    expect(screen.getByRole('alert')).toHaveTextContent('not affected');
  });
});

describe('career roadmap', () => {
  it('reopens a saved roadmap without requesting Gemini and preserves history without consent', async () => {
    consents = [consent('gemini_career_roadmap', false)];
    vi.mocked(resumeService.listSavedRoadmaps).mockResolvedValueOnce([{
      id: 'saved-roadmap', analysis_id: 'a1', target_role: 'Backend Engineer', roadmap: '', recommendations: [],
      structured: { goal: 'Saved plan', summary: 'Saved summary', notes: [], steps: [] },
      progress: { percent: 0, completed_items: 0, total_items: 0, completed_milestones: 0, total_milestones: 0, revision: 0 },
    }]);
    renderWithProviders(<CareerRoadmapPage />, { user: candidateUser });
    expect(await screen.findByRole('heading', { name: 'Saved plan' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Generate roadmap' })).not.toBeInTheDocument();
    expect(resumeService.requestCareerRoadmap).not.toHaveBeenCalled();
  });

  it('sends only the options the user chose and labels effort as an estimate', async () => {
    consents = [consent('gemini_career_roadmap', true)];
    const user = userEvent.setup();
    renderWithProviders(<CareerRoadmapPage />, { user: { ...candidateUser, target_role: 'Platform Engineer' } });
    await user.selectOptions(await screen.findByLabelText('Your experience level'), 'beginner');
    await user.type(screen.getByLabelText('Learning goals'), 'Deploy services');
    await user.click(screen.getByRole('button', { name: 'Generate roadmap' }));
    expect(resumeService.requestCareerRoadmap).toHaveBeenCalledWith('a1', {
      targetRole: 'Platform Engineer', experienceLevel: 'beginner', learningGoals: 'Deploy services' });
    expect(await screen.findByText('Estimate: about 2 weeks')).toBeInTheDocument();
  });
});
