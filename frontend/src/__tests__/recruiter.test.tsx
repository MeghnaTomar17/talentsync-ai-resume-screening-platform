import { useState } from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { SkillEditor } from '@/components/recruiter/SkillEditor';
import { filterAndSort } from '@/lib/candidates';
import { validateJobForm, type JobFormState } from '@/lib/jobForm';
import { JobDetailPage } from '@/pages/app/recruiter/JobDetailPage';
import { JobFormPage } from '@/pages/app/recruiter/JobFormPage';
import { CandidateComparePage } from '@/pages/app/recruiter/CandidateComparePage';
import { recruiterUser, renderWithProviders } from '@/test/render';
import type { CandidateComparison, Job, ScreeningCandidate } from '@/types/api';
import * as recruiterService from '@/services/recruiterService';

const cand = (id: string, extra: Partial<ScreeningCandidate>): ScreeningCandidate => ({
  id, rank: null, label: `${id}.pdf`, batch_id: 'b1', parse_status: 'parsed', ats_score: 50, semantic_score: 50,
  skill_overlap_score: 50, quality_score: 60, matched_skills: [], missing_skills: [], partial_matches: [],
  preferred_matched: [], preferred_missing: [], warnings: [], ocr_used: false, stale: false, created_at: '2026-11-13T10:00:00Z',
  scoring_version: 'ats-1.0', ...extra,
});
const candidates = [
  cand('asha', { rank: 1, ats_score: 80, skill_overlap_score: 100, matched_skills: ['Python', 'FastAPI'], preferred_matched: ['Kubernetes'] }),
  cand('ben', { rank: 2, ats_score: 60, skill_overlap_score: 40, matched_skills: ['Python'], warnings: ['Two-column layout'] }),
  cand('scan', { parse_status: 'failed', ats_score: null, error_code: 'pdf_no_text', error_message: 'No text could be extracted.' }),
];
const job: Job = {
  id: 'j1', title: 'Backend Engineer', organization: 'Acme', description: 'APIs', required_skills: ['Python', 'FastAPI'],
  preferred_skills: ['Kubernetes'], responsibilities: [], status: 'open', requirements_version: 2, extraction: {},
  created_at: '2026-11-13T10:00:00Z', updated_at: '2026-11-13T10:00:00Z', candidate_count: 3, parsed_count: 2, failed_count: 1, stale_count: 1,
};
const comparison: CandidateComparison = {
  job_id: 'j1', candidates: candidates.slice(0, 2), required_skills: ['Python', 'FastAPI'], preferred_skills: ['Kubernetes'],
  required_coverage: { Python: { asha: 'matched', ben: 'matched' }, FastAPI: { asha: 'matched', ben: 'partial' } },
  preferred_coverage: { Kubernetes: { asha: 'matched', ben: 'missing' } }, warnings: [],
};

vi.mock('@/services/recruiterService', () => ({
  getJob: vi.fn(async () => job),
  createJob: vi.fn(async () => job),
  updateJob: vi.fn(async () => job),
  parseJobDescription: vi.fn(async () => ({ required_skills: ['Python'], preferred_skills: [], responsibilities: [], education: [], method: 'rules', parser_version: '1', notes: [] })),
  listCandidates: vi.fn(async () => ({ job_id: 'j1', requirements_version: 2, scoring_version: 'ats-1.0',
    tie_break: 'ats_score desc, label, id asc', candidates, note: 'Scores are decision-support signals.' })),
  rescoreJob: vi.fn(), removeCandidate: vi.fn(), retryCandidate: vi.fn(), uploadCandidates: vi.fn(),
  setJobStatus: vi.fn(async () => ({ ...job, status: 'paused' })), deleteJob: vi.fn(), exportJobCsv: vi.fn(async () => undefined),
  getJobAnalytics: vi.fn(),
  compareCandidates: vi.fn(async () => comparison),
}));

beforeEach(() => vi.clearAllMocks());

describe('candidate filtering and sorting', () => {
  const base = { text: '', status: 'all' as const, skill: '', minScore: 0 };
  it('keeps server ranks and lists failed files last', () => {
    expect(filterAndSort(candidates, base, 'rank').map((c) => c.id)).toEqual(['asha', 'ben', 'scan']);
  });
  it('filters by skill, status, warnings and minimum score without re-ranking', () => {
    expect(filterAndSort(candidates, { ...base, skill: 'fastapi' }, 'rank').map((c) => c.id)).toEqual(['asha']);
    expect(filterAndSort(candidates, { ...base, skill: 'kube' }, 'rank').map((c) => c.id)).toEqual(['asha']);
    expect(filterAndSort(candidates, { ...base, status: 'failed' }, 'rank').map((c) => c.id)).toEqual(['scan']);
    expect(filterAndSort(candidates, { ...base, status: 'warnings' }, 'rank').map((c) => c.id)).toEqual(['ben']);
    const filtered = filterAndSort(candidates, { ...base, minScore: 70 }, 'rank');
    expect(filtered.map((c) => [c.id, c.rank])).toEqual([['asha', 1]]);
  });
  it('sorts by a score component', () => {
    expect(filterAndSort(candidates, base, 'quality').map((c) => c.id).slice(0, 2)).toEqual(['asha', 'ben']);
    expect(filterAndSort(candidates, base, 'name').map((c) => c.id)).toEqual(['asha', 'ben', 'scan']);
  });
});

describe('job form validation', () => {
  const form: JobFormState = { title: 'Backend Engineer', organization: '', description: '', required: [], preferred: [],
    responsibilities: [], minYears: '', maxYears: '', level: '', location: '', workMode: '' };
  it('requires a title and a description or skills', () => {
    expect(validateJobForm({ ...form, title: ' ' }).title).toBeTruthy();
    expect(validateJobForm(form).description).toBeTruthy();
    expect(validateJobForm({ ...form, required: ['Python'] })).toEqual({});
  });
  it('rejects an inverted experience range', () => {
    expect(validateJobForm({ ...form, description: 'x', minYears: '5', maxYears: '2' }).experience).toMatch(/greater/);
  });
});

function EditorHarness() {
  const [required, setRequired] = useState(['Python', 'Kafka']);
  const [preferred, setPreferred] = useState<string[]>([]);
  return (
    <>
      <SkillEditor label="Required skills" moveLabel="Move to preferred" onChange={setRequired} skills={required}
        onMove={(s) => { setRequired(required.filter((x) => x !== s)); setPreferred([...preferred, s]); }} />
      <SkillEditor label="Preferred skills" onChange={setPreferred} skills={preferred} />
    </>
  );
}

describe('skill editor', () => {
  it('adds, removes and moves skills between required and preferred', async () => {
    const user = userEvent.setup();
    renderWithProviders(<EditorHarness />);
    await user.type(screen.getByLabelText('Add to Required skills'), 'Docker, python{Enter}');
    const required = screen.getByRole('list', { name: 'Required skills' });
    expect(within(required).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['Python', 'Kafka', 'Docker']);
    await user.click(screen.getByRole('button', { name: 'Move to preferred: Kafka' }));
    expect(within(screen.getByRole('list', { name: 'Preferred skills' })).getByText('Kafka')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Remove Docker' }));
    expect(within(required).queryByText('Docker')).not.toBeInTheDocument();
  });
});

describe('job screening results', () => {
  it('shows ranked and failed candidates, stale notice and enables comparison of two', async () => {
    const user = userEvent.setup();
    renderWithProviders(<JobDetailPage />, { route: '/app/jobs/j1', path: '/app/jobs/:jobId', user: recruiterUser });
    const table = await screen.findByRole('table', { name: 'Candidate ranking' });
    const rows = within(table).getAllByRole('row').slice(1);
    expect(rows[0]).toHaveTextContent('asha.pdf');
    expect(rows[0]).toHaveTextContent('80');
    expect(rows[2]).toHaveTextContent('Failed: pdf_no_text');
    expect(within(rows[2]).getByRole('button', { name: 'Retry with file…' })).toBeInTheDocument();
    expect(screen.getByText(/scored before the requirements last changed/)).toBeInTheDocument();

    const compare = screen.getByRole('button', { name: /Compare selected \(0\/4\)/ });
    expect(compare).toBeDisabled();
    await user.click(screen.getByLabelText('Select asha.pdf for comparison'));
    await user.click(screen.getByLabelText('Select ben.pdf for comparison'));
    expect(screen.getByRole('button', { name: /Compare selected \(2\/4\)/ })).toBeEnabled();
    expect(screen.queryByLabelText('Select scan.pdf for comparison')).not.toBeInTheDocument();
  });

  it('changes the job status from the header', async () => {
    const user = userEvent.setup();
    renderWithProviders(<JobDetailPage />, { route: '/app/jobs/j1', path: '/app/jobs/:jobId', user: recruiterUser });
    await user.click(await screen.findByRole('button', { name: 'Pause' }));
    expect(recruiterService.setJobStatus).toHaveBeenCalledWith('j1', 'paused');
  });

  it('filters unsupported batch files and presents parsed, failed and duplicate outcomes', async () => {
    const user = userEvent.setup({ applyAccept: false });
    vi.mocked(recruiterService.uploadCandidates).mockResolvedValueOnce({
      batch: { id: 'batch-2', job_id: 'j1', status: 'completed_with_errors', file_count: 3, parsed_count: 1, failed_count: 1, duplicate_count: 1, created_at: '2026-11-13T11:00:00Z' },
      files: [
        { label: 'asha-rao.pdf', status: 'parsed', warnings: [] },
        { label: 'blank-scan.pdf', status: 'failed', message: 'No text could be extracted.', warnings: [] },
        { label: 'existing.pdf', status: 'duplicate', message: 'This resume was already screened.', warnings: [] },
      ],
    });
    renderWithProviders(<JobDetailPage />, { route: '/app/jobs/j1', path: '/app/jobs/:jobId', user: recruiterUser });
    const input = await screen.findByLabelText('Choose candidate resume PDFs');
    const parsed = new File(['synthetic resume'], 'asha-rao.pdf', { type: 'application/pdf' });
    const failed = new File(['synthetic scan'], 'blank-scan.pdf', { type: 'application/pdf' });
    const duplicate = new File(['existing synthetic resume'], 'existing.pdf', { type: 'application/pdf' });
    await user.upload(input, [parsed, failed, duplicate, new File(['notes'], 'notes.txt', { type: 'text/plain' })]);
    expect(await screen.findByText('Only PDF files are accepted; other files were left out.')).toBeInTheDocument();
    expect(screen.getByText('3 PDF(s) selected')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Upload and screen (3)' }));
    expect(await screen.findByText('Upload results')).toBeInTheDocument();
    expect(screen.getByText('1 parsed, 1 failed, 1 duplicate.')).toBeInTheDocument();
    expect(screen.getByText('This resume was already screened.')).toBeInTheDocument();
    expect(recruiterService.uploadCandidates).toHaveBeenCalledWith('j1', [parsed, failed, duplicate], expect.any(Function));
  });

  it('retries a failed file and reports a successful re-parse', async () => {
    const user = userEvent.setup();
    vi.mocked(recruiterService.retryCandidate).mockResolvedValueOnce({ label: 'scan.pdf', status: 'parsed', warnings: [] });
    renderWithProviders(<JobDetailPage />, { route: '/app/jobs/j1', path: '/app/jobs/:jobId', user: recruiterUser });
    await screen.findByRole('table', { name: 'Candidate ranking' });
    const replacement = new File(['replacement synthetic resume'], 'replacement.pdf', { type: 'application/pdf' });
    await user.upload(screen.getByLabelText('Replacement file for scan.pdf'), replacement);
    expect(await screen.findByText('File parsed and scored.')).toBeInTheDocument();
    expect(recruiterService.retryCandidate).toHaveBeenCalledWith('j1', 'scan', replacement);
  });

  it('creates a recruiter job only after required fields are valid', async () => {
    const user = userEvent.setup();
    vi.mocked(recruiterService.createJob).mockResolvedValueOnce({ ...job, id: 'new' });
    renderWithProviders(<JobFormPage />, { route: '/app/jobs/new', path: '/app/jobs/new', user: recruiterUser });
    await user.click(screen.getByRole('button', { name: 'Save and open' }));
    expect(await screen.findByText('Enter a job title.')).toBeInTheDocument();
    expect(recruiterService.createJob).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText(/Job title/), 'Platform Engineer');
    await user.type(screen.getByLabelText(/Job description/), 'Build Python services and APIs.');
    await user.click(screen.getByRole('button', { name: 'Save and open' }));
    expect(await screen.findByText('Job created.')).toBeInTheDocument();
    expect(recruiterService.createJob).toHaveBeenCalledWith(expect.objectContaining({
      title: 'Platform Engineer', description: 'Build Python services and APIs.', status: 'open',
    }));
  });
});

describe('candidate comparison table', () => {
  it('shows the same criteria for every candidate', async () => {
    renderWithProviders(<CandidateComparePage />, { route: '/app/jobs/j1/compare?ids=asha,ben', path: '/app/jobs/:jobId/compare', user: recruiterUser });
    const required = await screen.findByRole('table', { name: 'Required skills' });
    const fastapi = within(required).getByRole('row', { name: /FastAPI/ });
    expect(fastapi).toHaveTextContent('✓ Found');
    expect(fastapi).toHaveTextContent('≈ Related');
    expect(within(required).getByRole('row', { name: /Total found/ })).toHaveTextContent('2 of 2');
    const scores = screen.getByRole('table', { name: 'Scores and extraction' });
    expect(within(scores).getByRole('row', { name: /Warnings/ })).toHaveTextContent('Two-column layout');
  });
});
