import { beforeEach, describe, expect, it, vi } from 'vitest';
import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { GoogleSignInButton } from '@/components/auth/GoogleSignInButton';
import { LoginPage } from '@/pages/auth/LoginPage';
import { GoogleOnboardingPage } from '@/pages/auth/GoogleOnboardingPage';
import * as authService from '@/services/authService';
import { renderWithProviders } from '@/test/render';

describe('Google authentication entry points', () => {
  beforeEach(() => vi.restoreAllMocks());

  it('shows no provider button when backend OAuth is disabled', async () => {
    vi.spyOn(authService, 'googleAuthEnabled').mockResolvedValue(false);
    renderWithProviders(<GoogleSignInButton />);
    await waitFor(() => expect(authService.googleAuthEnabled).toHaveBeenCalledOnce());
    expect(screen.queryByText(/or continue with/i)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /continue with google/i })).not.toBeInTheDocument();
  });

  it('renders Google sign-in on the login form only when configured', async () => {
    vi.spyOn(authService, 'googleAuthEnabled').mockResolvedValue(true);
    vi.spyOn(authService, 'beginGoogleSignIn').mockImplementation(() => undefined);
    renderWithProviders(<LoginPage />, { route: '/auth/login', path: '/auth/login', user: null });
    const button = await screen.findByRole('button', { name: /continue with google/i });
    await userEvent.setup().click(button);
    expect(authService.beginGoogleSignIn).toHaveBeenCalledOnce();
  });

  it('lets a first-time user choose recruiter role and completes onboarding', async () => {
    const complete = vi.spyOn(authService, 'completeGoogleOnboarding').mockResolvedValue({
      id: 'google-user', email: 'person@example.test', display_name: 'Person', role: 'recruiter',
      organization: 'Example Org', created_at: '2026-12-14T00:00:00Z', has_password: false,
    });
    renderWithProviders(<GoogleOnboardingPage />, { route: '/auth/google/onboarding', path: '/auth/google/onboarding', user: null });
    const user = userEvent.setup();
    await user.click(screen.getByRole('radio', { name: /recruiter/i }));
    await user.type(screen.getByLabelText(/display name/i), 'Casey Recruiter');
    await user.type(screen.getByLabelText(/organization/i), 'Example Org');
    await user.click(screen.getByRole('button', { name: /continue to talentsync/i }));
    expect(complete).toHaveBeenCalledWith({
      role: 'recruiter', display_name: 'Casey Recruiter', organization: 'Example Org',
    });
  });

  it('shows a recoverable message when first-time onboarding expires', async () => {
    vi.spyOn(authService, 'completeGoogleOnboarding').mockRejectedValue(new Error('Google sign-in expired. Start again.'));
    renderWithProviders(<GoogleOnboardingPage />, { route: '/auth/google/onboarding', path: '/auth/google/onboarding', user: null });
    await userEvent.setup().click(screen.getByRole('button', { name: /continue to talentsync/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Google sign-in expired. Start again.');
  });
});
