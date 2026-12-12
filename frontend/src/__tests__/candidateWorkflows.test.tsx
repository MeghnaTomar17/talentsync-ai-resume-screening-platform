import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ResumeUploadPage } from '@/pages/app/ResumeUploadPage';
import { JobMatchesPage } from '@/pages/app/JobMatchesPage';
import { SkillGapsPage } from '@/pages/app/SkillGapsPage';
import { candidateUser, renderWithProviders } from '@/test/render';
import * as resumeService from '@/services/resumeService';
import type { Analysis, AnalysisSummary, Resume } from '@/types/api';

const summary: AnalysisSummary = {
  id: 'analysis-1', created_at: '2026-11-13T10:00:00Z', resume_id: 'resume-1', resume_name: 'Asha Rao.pdf',
  version_number: 1, job_title: 'Backend Engineer', job_source: 'provided', ats_score: 82,
  scoring_version: 'ats-1.0', extractor_version: 'extractor-1', vocabulary_version: 'skills-1',
};

const analysis: Analysis = {
  ...summary,
  result: {
    extracted_skills: ['Python', 'FastAPI', 'GCP'], categorized_skills: { programming: ['Python'], frameworks: ['FastAPI'] },
    skill_confidence: 0.9, skill_count: 3, extraction_method: 'regex',
    top_jobs: [
      { job_title: 'Platform Engineer', job_description: 'Build cloud services.', semantic_score: 76, matched_skills: ['Python'], missing_skills: ['Kubernetes'], match_explanation: 'Strong Python overlap.' },
      { job_title: 'Backend Engineer', job_description: 'Build APIs.', semantic_score: 88, matched_skills: ['Python', 'FastAPI'], missing_skills: ['AWS'], match_explanation: 'API experience matches.' },
    ],
    best_match: { job_title: 'Backend Engineer', job_description: 'Build APIs.', semantic_score: 88, matched_skills: ['Python'], missing_skills: ['Kubernetes'] },
    matched_skills: ['Python'], missing_skills: ['Kubernetes', 'AWS'],
    partial_matches: [{ skill: 'AWS', related_skills: ['GCP'] }],
    skill_details: [{ skill: 'Python', category: 'programming', method: 'alias', section: 'Experience', evidence: 'Built Python APIs', evidence_type: 'prose', mentions: 1, aliases: ['python'] }],
    retrieval_method: 'faiss', job_data_note: 'Recommendations use the sample job dataset.',
  },
};

const resume: Resume = {
  id: 'resume-1', display_name: 'Asha Rao.pdf', created_at: '2026-11-12T10:00:00Z', updated_at: '2026-11-12T10:00:00Z',
  version_count: 1, versions: [], latest_version: {
    version_number: 1, original_filename: 'asha-rao.pdf', file_size: 1024, content_hash: 'synthetic-hash',
    parse_status: 'ok', parser_version: 'parser-1', extraction_metadata: {}, created_at: '2026-11-12T10:00:00Z',
  },
};

vi.mock('@/services/resumeService', () => ({
  listResumes: vi.fn(), createResume: vi.fn(), createAnalysis: vi.fn(), listAnalyses: vi.fn(), getAnalysis: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(resumeService.listResumes).mockResolvedValue([]);
  vi.mocked(resumeService.createResume).mockResolvedValue(resume);
  vi.mocked(resumeService.createAnalysis).mockResolvedValue(analysis);
  vi.mocked(resumeService.listAnalyses).mockResolvedValue([summary]);
  vi.mocked(resumeService.getAnalysis).mockResolvedValue(analysis);
});

describe('candidate resume upload workflow', () => {
  it('rejects a non-PDF, accepts a PDF, and shows the saved analysis confirmation', async () => {
    const user = userEvent.setup({ applyAccept: false });
    renderWithProviders(<ResumeUploadPage />, { route: '/app/upload', user: candidateUser });
    const input = screen.getByLabelText('Choose a PDF resume');

    await user.upload(input, new File(['not a resume'], 'notes.txt', { type: 'text/plain' }));
    expect(await screen.findByText('Only PDF files are supported.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Upload and analyze' })).not.toBeInTheDocument();

    const pdf = new File(['synthetic resume'], 'asha-rao.pdf', { type: 'application/pdf' });
    await user.upload(input, pdf);
    await user.type(screen.getByLabelText('Job title'), 'Backend Engineer');
    await user.type(screen.getByLabelText('Job description'), 'Python API role');
    await user.click(screen.getByRole('button', { name: 'Upload and analyze' }));

    expect(await screen.findByText('Resume saved and analyzed.')).toBeInTheDocument();
    expect(resumeService.createResume).toHaveBeenCalledWith(pdf, expect.any(Function));
    await waitFor(() => expect(resumeService.createAnalysis).toHaveBeenCalledWith('resume-1', {
      title: 'Backend Engineer', description: 'Python API role',
    }));
  });

  it('explains the 5 MB limit before starting an upload', async () => {
    const user = userEvent.setup();
    renderWithProviders(<ResumeUploadPage />, { route: '/app/upload', user: candidateUser });
    const oversized = new File([new Uint8Array(5 * 1024 * 1024 + 1)], 'large.pdf', { type: 'application/pdf' });
    await user.upload(screen.getByLabelText('Choose a PDF resume'), oversized);
    expect(await screen.findByText('The file is larger than the 5 MB limit.')).toBeInTheDocument();
    expect(resumeService.createResume).not.toHaveBeenCalled();
  });
});

describe('candidate recommendations and skill gaps', () => {
  it('shows why a sample role matched and the job skills the candidate can evidence', async () => {
    renderWithProviders(<JobMatchesPage />, { route: '/app/job-matches?analysis=analysis-1', user: candidateUser });
    expect(await screen.findByRole('heading', { name: 'Recommended roles' })).toBeInTheDocument();
    expect(await screen.findByText('Strong Python overlap.')).toBeInTheDocument();
    expect(screen.getAllByText(/sample dataset \(not a live vacancy\)/)).toHaveLength(2);
    expect(screen.getByText('FastAPI')).toBeInTheDocument();
    expect(screen.getByText('Kubernetes')).toBeInTheDocument();
  });

  it('distinguishes related skills from missing skills and shows resume evidence', async () => {
    renderWithProviders(<SkillGapsPage />, { route: '/app/skill-gaps?analysis=analysis-1', user: candidateUser });
    expect(await screen.findByRole('heading', { name: 'Gaps for Backend Engineer' })).toBeInTheDocument();
    expect(screen.getByText('Built Python APIs')).toBeInTheDocument();
    expect(screen.getByText('related in your resume: GCP')).toBeInTheDocument();
    expect(screen.getAllByText('Kubernetes').length).toBeGreaterThan(0);
    expect(screen.getAllByText('AWS').length).toBeGreaterThan(0);
  });

  it('shows an actionable failure state when a saved analysis cannot be loaded', async () => {
    vi.mocked(resumeService.getAnalysis).mockRejectedValueOnce(new Error('Temporary service failure'));
    renderWithProviders(<JobMatchesPage />, { route: '/app/job-matches?analysis=analysis-1', user: candidateUser });
    expect(await screen.findByText('Could not load the analysis')).toBeInTheDocument();
    expect(screen.getByText('Reload the page to try again.')).toBeInTheDocument();
  });
});
