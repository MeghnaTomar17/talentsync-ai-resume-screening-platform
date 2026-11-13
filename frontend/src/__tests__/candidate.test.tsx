import { describe, expect, it, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AnalysisHistoryPage } from '@/pages/app/AnalysisHistoryPage';
import { AnalysisComparePage } from '@/pages/app/AnalysisComparePage';
import { missingAcrossJobs } from '@/lib/skills';
import { candidateUser, renderWithProviders } from '@/test/render';
import type { AnalysisComparison, AnalysisSummary, AnalyzeResumeData } from '@/types/api';

const summary = (id: string, version: number, created: string): AnalysisSummary => ({
  id, created_at: created, resume_id: 'r1', resume_name: 'CV.pdf', version_number: version, job_title: 'Backend Engineer',
  job_source: 'provided', ats_score: 60 + version, scoring_version: 'ats-1.0', extractor_version: 'e', vocabulary_version: 'v',
});
const analyses = [summary('a2', 2, '2026-11-13T10:00:00Z'), summary('a1', 1, '2026-11-12T10:00:00Z')];
const comparison: AnalysisComparison = {
  first: analyses[1], second: analyses[0],
  scores: {
    ats_score: { first: 61, second: 64.5, change: 3.5 },
    semantic_score: { first: 60, second: 60, change: 0 },
    skill_overlap_score: { first: 40, second: 50, change: 10 },
    quality_score: { first: 70, second: null, change: null },
  },
  skills_added: ['Kubernetes'], skills_removed: [], skills_in_both: ['Python'],
  missing_skills_first: ['Kubernetes', 'AWS'], missing_skills_second: ['AWS'],
  same_job: true, comparable: false, warnings: ['Different skill-extractor versions: some skill differences may come from the extractor.'],
};

vi.mock('@/services/resumeService', () => ({
  listAnalyses: vi.fn(async () => analyses),
  deleteAnalysis: vi.fn(async () => null),
  compareAnalyses: vi.fn(async () => comparison),
}));

describe('analysis history', () => {
  it('enables comparison only when two analyses are selected', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AnalysisHistoryPage />, { user: candidateUser });
    const button = await screen.findByRole('button', { name: /Compare selected \(0\/2\)/ });
    expect(button).toBeDisabled();
    const boxes = screen.getAllByRole('checkbox');
    await user.click(boxes[0]);
    expect(screen.getByRole('button', { name: /Compare selected \(1\/2\)/ })).toBeDisabled();
    await user.click(boxes[1]);
    expect(screen.getByRole('button', { name: /Compare selected \(2\/2\)/ })).toBeEnabled();
  });
});

describe('analysis comparison', () => {
  it('shows score changes, skill differences and warnings', async () => {
    renderWithProviders(<AnalysisComparePage />, { route: '/app/compare?first=a1&second=a2', user: candidateUser });
    const table = await screen.findByRole('table', { name: 'Score comparison' });
    const ats = within(table).getByRole('row', { name: /ATS score/ });
    expect(ats).toHaveTextContent('61');
    expect(ats).toHaveTextContent('+3.5');
    expect(within(table).getByRole('row', { name: /Resume quality/ })).toHaveTextContent('—');
    expect(screen.getByText('Kubernetes', { selector: '.badge-success' })).toBeInTheDocument();
    expect(screen.getByText(/Different skill-extractor versions/)).toBeInTheDocument();
    expect(screen.getByText(/Not directly comparable/)).toBeInTheDocument();
  });
});

describe('skill gaps across recommended jobs', () => {
  it('counts missing skills over the recommended jobs, most common first', () => {
    const result = {
      top_jobs: [
        { job_title: 'A', job_description: '', semantic_score: 1, missing_skills: ['AWS', 'Docker'] },
        { job_title: 'B', job_description: '', semantic_score: 1, missing_skills: ['AWS'] },
        { job_title: 'C', job_description: '', semantic_score: 1 },
      ],
    } as unknown as AnalyzeResumeData;
    expect(missingAcrossJobs(result)).toEqual([{ skill: 'AWS', count: 2 }, { skill: 'Docker', count: 1 }]);
  });
});
