import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Button from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { useAuth } from '@/hooks/useAuth';
import { completeGoogleOnboarding } from '@/services/authService';
import type { Role } from '@/types/api';

export function GoogleOnboardingPage() {
  const navigate = useNavigate();
  const { setUser } = useAuth();
  const [role, setRole] = useState<Role>('candidate');
  const [displayName, setDisplayName] = useState('');
  const [organization, setOrganization] = useState('');
  const [error, setError] = useState('');
  const [pending, setPending] = useState(false);

  async function finish() {
    setPending(true);
    setError('');
    try {
      const user = await completeGoogleOnboarding({
        role,
        display_name: displayName.trim() || undefined,
        organization: role === 'recruiter' ? organization.trim() || undefined : undefined,
      });
      setUser(user);
      navigate('/app', { replace: true });
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not complete account setup.');
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="auth-card">
      <div>
        <h1>Finish creating your account</h1>
        <p>Choose your TalentSync workspace. You can change your profile details later.</p>
      </div>
      <fieldset className="role-choice">
        <legend>I am a</legend>
        <label className={role === 'candidate' ? 'role-option selected' : 'role-option'}>
          <input checked={role === 'candidate'} name="google-role" onChange={() => setRole('candidate')} type="radio" />
          <span><strong>Candidate</strong> — analyse my own resume</span>
        </label>
        <label className={role === 'recruiter' ? 'role-option selected' : 'role-option'}>
          <input checked={role === 'recruiter'} name="google-role" onChange={() => setRole('recruiter')} type="radio" />
          <span><strong>Recruiter</strong> — screen candidates for a job</span>
        </label>
      </fieldset>
      <label>
        Display name (optional)
        <Input autoComplete="name" maxLength={120} onChange={(event) => setDisplayName(event.target.value)} value={displayName} />
      </label>
      {role === 'recruiter' && (
        <label>
          Organization (optional)
          <Input autoComplete="organization" maxLength={200} onChange={(event) => setOrganization(event.target.value)} value={organization} />
        </label>
      )}
      {error && <p className="field-error" role="alert">{error}</p>}
      <Button disabled={pending} onClick={() => void finish()} type="button">
        {pending ? 'Creating account…' : 'Continue to TalentSync'}
      </Button>
      <a href="/auth/login">Cancel and return to sign in</a>
    </section>
  );
}
