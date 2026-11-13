import { describe, expect, it, vi } from 'vitest';
import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AccountPage } from '@/pages/app/AccountPage';
import { candidateUser, renderWithProviders } from '@/test/render';
import * as authService from '@/services/authService';

vi.mock('@/services/authService', () => ({
  getCurrentUser: vi.fn(),
  logout: vi.fn(),
  logoutEverywhere: vi.fn(),
  deleteAccount: vi.fn(),
  exportMyData: vi.fn(async () => undefined),
  changePassword: vi.fn(async () => null),
  updateProfile: vi.fn(async (payload: Record<string, string>) => ({ ...candidateUser, ...payload })),
}));
vi.mock('@/services/resumeService', () => ({ listConsents: vi.fn(async () => []), listConsentHistory: vi.fn(async () => []) }));

describe('account and privacy', () => {
  it('saves the profile with the target role', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AccountPage />, { user: candidateUser });
    await user.type(screen.getByLabelText(/Target role/), 'Data Engineer');
    await user.click(screen.getByRole('button', { name: 'Save profile' }));
    expect(authService.updateProfile).toHaveBeenCalledWith({ display_name: 'Asha Rao', target_role: 'Data Engineer' });
  });

  it('validates the new password before sending it', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AccountPage />, { user: candidateUser });
    await user.type(screen.getByLabelText('Current password'), 'old password 123');
    await user.type(screen.getByLabelText('New password'), 'a new passphrase');
    await user.type(screen.getByLabelText('Repeat new password'), 'a different one');
    expect(screen.getByRole('alert')).toHaveTextContent('do not match');
    expect(screen.getByRole('button', { name: 'Change password' })).toBeDisabled();
    expect(authService.changePassword).not.toHaveBeenCalled();
  });

  it('downloads the data export', async () => {
    const user = userEvent.setup();
    renderWithProviders(<AccountPage />, { user: candidateUser });
    await user.click(screen.getByRole('button', { name: 'Download my data' }));
    expect(authService.exportMyData).toHaveBeenCalled();
  });
});
