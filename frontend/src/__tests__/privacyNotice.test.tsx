import { describe, expect, it } from 'vitest';
import { screen } from '@testing-library/react';
import { PrivacyNoticePage } from '@/pages/PrivacyNoticePage';
import { renderWithProviders } from '@/test/render';

describe('public privacy notice', () => {
  it('explains stored resume data, optional Gemini consent, and deletion limits', () => {
    renderWithProviders(<PrivacyNoticePage />, { route: '/privacy' });
    expect(screen.getByRole('heading', { name: 'Privacy notice' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Optional Gemini features' })).toBeInTheDocument();
    expect(screen.getByText(/Existing backups can retain copies/)).toBeInTheDocument();
    expect(screen.getByText(/internal, synthetic, and smoke-test accounts must be excluded/i)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Return to TalentSync' })).toHaveAttribute('href', '/');
  });
});
