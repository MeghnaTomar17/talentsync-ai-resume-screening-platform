import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { RequireAuth } from '@/components/auth/RequireAuth';
import { AppLayout } from '@/layouts/AppLayout';
import { candidateUser, recruiterUser, renderWithProviders } from '@/test/render';

vi.mock('@/services/authService', () => ({
  getCurrentUser: vi.fn(async () => null),
  logout: vi.fn(async () => null),
}));

describe('protected routes', () => {
  it('redirects a signed-out visitor to sign-in', async () => {
    renderWithProviders(<RequireAuth><p>Secret page</p></RequireAuth>, { route: '/app/resumes', user: null });
    expect(await screen.findByText('Login page')).toBeInTheDocument();
    expect(screen.queryByText('Secret page')).not.toBeInTheDocument();
  });

  it('blocks a page meant for the other role', () => {
    renderWithProviders(<RequireAuth role="recruiter"><p>Jobs</p></RequireAuth>, { user: candidateUser });
    expect(screen.getByText('Not available for your account')).toBeInTheDocument();
    expect(screen.queryByText('Jobs')).not.toBeInTheDocument();
  });

  it('shows the page to the right role', () => {
    renderWithProviders(<RequireAuth role="candidate"><p>My resumes</p></RequireAuth>, { user: candidateUser });
    expect(screen.getByText('My resumes')).toBeInTheDocument();
  });
});

describe('role-based navigation', () => {
  it('shows candidate pages to candidates only', () => {
    renderWithProviders(<AppLayout />, { route: '/app', user: candidateUser });
    const nav = screen.getByRole('navigation', { name: 'Application navigation' });
    for (const label of ['My Resumes', 'Job Matches', 'Skill Gaps', 'Career Coach', 'Analysis History']) {
      expect(nav).toHaveTextContent(label);
    }
    expect(nav).not.toHaveTextContent('Jobs');
  });

  it('shows recruiter pages to recruiters only', () => {
    renderWithProviders(<AppLayout />, { route: '/app', user: recruiterUser });
    const nav = screen.getByRole('navigation', { name: 'Application navigation' });
    expect(nav).not.toHaveTextContent('My Resumes');
    expect(nav).not.toHaveTextContent('Career Coach');
  });
});
