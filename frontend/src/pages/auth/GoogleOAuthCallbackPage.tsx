import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { ME_KEY } from '@/hooks/useAuth';
import { useToast } from '@/hooks/useToast';
import { getCurrentUser } from '@/services/authService';

const MESSAGES: Record<string, string> = {
  account_exists: 'An account already uses this email. Sign in with your password, then link Google from account settings.',
  email_belongs_to_another_account: 'That Google email belongs to another TalentSync account. Sign in to that account to link it.',
  google_identity_in_use: 'This Google account is already linked to a different TalentSync account.',
  link_session_expired: 'Your account session expired. Sign in again and retry linking Google.',
  account_unavailable: 'This TalentSync account is unavailable. Contact support if you need help.',
  sign_in_failed: 'Google sign-in could not be completed. Please try again.',
};

export function GoogleOAuthCallbackPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [message, setMessage] = useState('Completing Google sign-in…');

  useEffect(() => {
    let active = true;
    const result = params.get('error');
    if (result && result !== 'signed_in' && result !== 'linked') {
      setMessage(MESSAGES[result] ?? 'Google sign-in was cancelled or failed. Please try again.');
      return () => { active = false; };
    }
    getCurrentUser().then((user) => {
      if (!active) return;
      if (!user) throw new Error('TalentSync session was not created. Please try again.');
      queryClient.clear();
      queryClient.setQueryData(ME_KEY, user);
      if (result === 'linked') showToast('Google account linked.');
      navigate('/app', { replace: true });
    }).catch((failure: unknown) => {
      if (active) setMessage(failure instanceof Error ? failure.message : 'Google sign-in failed.');
    });
    return () => { active = false; };
  }, [navigate, params, queryClient, showToast]);

  return (
    <section className="auth-card" aria-live="polite">
      <h1>{params.get('error') && !['signed_in', 'linked'].includes(params.get('error') ?? '') ? 'Sign-in issue' : 'Google sign-in'}</h1>
      <p role="status">{message}</p>
      {message !== 'Completing Google sign-in…' && <a href="/auth/login">Return to sign in</a>}
    </section>
  );
}
