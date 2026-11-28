import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import { Progress } from '@/components/ui/Progress';
import { AppLayout } from '@/layouts/AppLayout';
import { AuthLayout } from '@/layouts/AuthLayout';
import { candidateUser, renderWithProviders } from '@/test/render';

vi.mock('@/services/authService', () => ({ getCurrentUser: vi.fn(), logout: vi.fn() }));

describe('accessibility basics', () => {
  it('progress bars expose their value and name', () => {
    renderWithProviders(<Progress label="Skill overlap score" value={142} />);
    const bar = screen.getByRole('progressbar', { name: 'Skill overlap score' });
    expect(bar).toHaveAttribute('aria-valuenow', '100');
    expect(bar).toHaveAttribute('aria-valuemin', '0');
    expect(bar).toHaveAttribute('aria-valuemax', '100');
  });

  it('the workspace starts with a skip link to the main content', () => {
    const { container } = renderWithProviders(<AppLayout />, { user: candidateUser });
    const skip = screen.getByRole('link', { name: 'Skip to main content' });
    expect(container.querySelector('a')).toBe(skip);
    expect(skip).toHaveAttribute('href', '#main-content');
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
    // The account menu keeps an accessible name when the visible name is hidden on phones
    expect(screen.getByRole('button', { name: 'Asha Rao, account menu' })).toBeInTheDocument();
  });

  it('auth pages leave the only <h1> to the page itself', () => {
    renderWithProviders(<AuthLayout />);
    expect(screen.queryAllByRole('heading', { level: 1 })).toHaveLength(0);
    expect(screen.getByRole('main')).toHaveAttribute('id', 'main-content');
  });
});

describe('page titles', () => {
  it('workspace pages set a descriptive document title', () => {
    renderWithProviders(<AppLayout />, { user: candidateUser, route: '/app/history' });
    expect(document.title).toBe('Analysis history · TalentSync AI');
  });
});
